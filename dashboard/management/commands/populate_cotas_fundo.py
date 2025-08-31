from django.core.management.base import BaseCommand
from dashboard.models import CotasFundo, FundInfo
import pandas as pd
from datetime import datetime, timedelta
import os
from django.contrib.auth.models import User
import requests
from django.db.models import Max
from .populate_classes import UploadContasPagar, UploadCotasAplicadas, UploadDisponibilidade, UploadFundoCotas, UploadContasReceber, UploadCompromissada

class GetToken:

    def get_jwt_token(self, token, login):
        url = 'https://apis.vortx.com.br/vxlogin/api/user/AuthUserApi'
        data = {'token': token, 'login': login}
        response = requests.post(url, json=data)
        jwt_token = response.json()['token']
        return jwt_token

class GetFundoDataHistory(GetToken):

    def __init__(self, data, cnpj_lista, token, login):
        self.date = data
        self.cnpj_list = cnpj_lista
        self.token = token
        self.login = login

    def get_xlsx_link(self):
        
        jwt_token = self.get_jwt_token(self.token, self.login)

        url = 'https://apis.vortx.com.br/frontier/graphql'

        query = '''
        query GetCarteiraXlsx($cnpj: [String]!, $data: Date!) {
            getCarteiraXlsx(
            cnpj: $cnpj, 
            data: $data
            )
        }
        '''

        variables = {
            "cnpj": self.cnpj_list,
            "data": self.date
        }

        json = {
            "query": query,
            "variables": variables
        }

        headers = {
            "Authorization": f"Bearer {jwt_token}"
        }

        response = requests.post(url, json=json, headers=headers)
        # print(f"Código de resposta é: {response.status_code}")

        
        if response.status_code == 200:
            url_xlsx = response.json()['data']['getCarteiraXlsx']
            if url_xlsx is not None:
                return response
        
        else:
            print(f"Erro {response.status_code}. {response.text}")

class StructureLoginInformation:

    def __init__(self):
        pass

    def create_lists_with_authentication(self):

        data = FundInfo.objects.values()
        df = pd.DataFrame.from_records(data)

        return df
    
    def get_login_and_token_by_cnpj(self):

        df = self.create_lists_with_authentication()
        return df

class TransformFundosData:

    def __init__(self):
        pass

    def download_and_parse_xlsx(self, url):

        response = requests.get(url)
        with open('temp.xlsx', 'wb') as file:
            file.write(response.content)
        
        dict_df = pd.read_excel('temp.xlsx', sheet_name=None)
        os.remove('temp.xlsx')
        
        return dict_df
    
class Command(BaseCommand):

    def __init__(self):
        super().__init__()
    
    def handle_response(self, response):

        if response is not None and response.status_code == 200:

            #print("Conditions where met, transforming data...")
            xlsx_url = response.json()['data']['getCarteiraXlsx']
            
            dict_df =  TransformFundosData().download_and_parse_xlsx(xlsx_url)

            return dict_df

        return {}
    
    def upload_to_tables(self, date, dict_df: dict):

        upload_dict = {
            'InfoGerais': UploadFundoCotas,
            'Pagar': UploadContasPagar,
            'Receber': UploadContasReceber,
            'Disponibilidade': UploadDisponibilidade,
            'CotasAplicadas': UploadCotasAplicadas,
            'Compromissada': UploadCompromissada
        }

        cnpj_dict = dict_df['InfoGerais'].set_index('carteira')['cnpjFundo'].to_dict()

        for key in ['InfoGerais', 'Pagar', 'Receber', 'Disponibilidade', 'CotasAplicadas', 'Compromissada']:

            df = dict_df[key]
            df.fillna(0, inplace=True)

            if 'cnpjFundo' not in df.columns:
                df['cnpjFundo'] = df['carteira'].map(cnpj_dict)

            if 'dataAtual' not in df.columns:
                df['data'] = date
            
            # print(df)
            uploader = upload_dict[key]
            # print(f'Uploading to table {key}...')
            df['cnpjFundo'] = df['cnpjFundo'].str.replace('.', '').str.replace('/', '').str.replace('-', '')
            # print(f"O cnpj que vai ser uplodado é: {df['cnpjFundo'].unique()}")
            uploader(df).upload_table()


    def handle(self, *args, **kwargs):
        
        yesterday = (datetime.today() - timedelta(1)).strftime(r"%Y-%m-%d")
        print(yesterday)
        authentication_df = StructureLoginInformation().get_login_and_token_by_cnpj()
        # print(f"Authentication df: {authentication_df.columns}")
            
        print('Iterating through authentication dataframe...')
        for _, row in authentication_df.iterrows():
            cnpj_list = row['cnpj_fundo']
            token = row['token']
            login = row['login'] 
            
            
            last_date = CotasFundo.objects.filter(cnpj_fundo=cnpj_list).aggregate(max_date=Max('data'))['max_date']

            if last_date is None:
                last_date = '2023-01-01'
            else:
                last_date = last_date.strftime("%Y-%m-%d")
    
            
            start_date = datetime.strptime(last_date, '%Y-%m-%d').date() + timedelta(1)
            date_range = pd.date_range(start=start_date, end=yesterday, freq='1D')
            date_range = list(map(lambda x: x.strftime('%Y-%m-%d'), date_range))

            print(F"CNPJ é: {cnpj_list}")
            print(start_date, yesterday)
            for date in date_range:
                print(f'Calling Vortx API for {date}')   
                response = GetFundoDataHistory(date, cnpj_list, token, login).get_xlsx_link()
                
                if response is None or response.json()['data']['getCarteiraXlsx'] == '':
                    print("Sem resposta.")
                    pass
                else:
                    print("Tratando resposta...")
                    dict_df = self.handle_response(response)
                    print('Populando tabela de cotas...')
                    if len(dict_df) > 0:
                        self.upload_to_tables(date, dict_df)