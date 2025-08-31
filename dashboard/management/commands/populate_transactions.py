from django.core.management.base import BaseCommand
from dashboard.models import CotasFundo, FundInfo
import pandas as pd
from datetime import datetime, timedelta
import os
from django.contrib.auth.models import User
import requests
from django.db.models import Max
from .populate_classes import UploadContasPagar, UploadCotasAplicadas, UploadDisponibilidade, UploadFundoCotas, UploadContasReceber, UploadCompromissada, UploadLiquidacao, UploadAquisicao
from django.core.management.base import BaseCommand
from dashboard.models import ArquivoAquisicao, FundInfo, ArquivoLiquidacao
import pandas as pd
from datetime import datetime, timedelta
import os
from django.contrib.auth.models import User
import requests
from django.db.models import Max


class GetFundsTransactions:

    def __init__(self, report_type, cnpj_fundo, date_start, date_end, handshake, environment='production'):

        self.report_type = report_type
        self.cnpj_fundo = cnpj_fundo
        self.date_start = date_start
        self.date_end = date_end
        self.handshake = handshake
        self.environment = environment

    def get_transactions(self):
        """
        Fetches a report from Vórtx Receivables System.
    
            :param report_type: Type of report ('aquisicao', 'liquidacao', 'recompra')
            :param cnpj_fundo: CNPJ of the fund, format 'XX.XXX.XXX/XXXX-XX'
            :param date_start: Start date for the report, format 'YYYY-MM-DD'
            :param date_end: End date for the report, format 'YYYY-MM-DD'
            :param handshake: Authorization key
            :param environment: 'production' or 'homologacao' (default is 'production')
            :return: The API response
            """
            # Base URLs for the API for different environments
        base_urls = {
            'production': 'https://apis.vortx.com.br',
            'homologacao': 'https://apis-stg.vortx.com.br'
        }
    
        # Ensure valid environment is selected
        if self.environment not in base_urls:
            raise ValueError("Invalid environment. Choose 'production' or 'homologacao'.")
    
        # Construct the request URL
        url = f"{base_urls[self.environment]}/vxrecebiveis/relatorios/{self.report_type}?cnpjFundo={self.cnpj_fundo}&dataInicial={self.date_start}&dataFinal={self.date_end}"
    
        # Set the request headers with the Authorization key
        headers = {
            'Authorization': self.handshake
        }
    
        # Perform the GET request
        response = requests.get(url, headers=headers)
    
        # Check if the response was successful
        return response
    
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

class GetAccess:

    def __init__(self, user_id):
        self.user_id = user_id

    def check_superuser(self):

        is_superuser = User.objects.filter(id=self.user_id).values_list('is_superuser', flat=True).distinct()
        return is_superuser[0]
    
    def get_api_access(self):

        access_data = FundInfo.objects.filter(user_id=self.user_id).values_list('cnpj_fundo', 'token', 'login', 'handshake').distinct()
        
        df = pd.DataFrame.from_records(access_data, columns=['cnpj_fundo', 'token', 'login', 'handshake'])

        #grouped_df = df.groupby(['token', 'login'])['cnpj_fundo'].apply(list).reset_index(name='cnpj_list') # Esse cara aqui só pode chamar quando for possível puxar um CNPJ válido com um inválido da API
        print(df)
        return df


class Command(BaseCommand):

    def __init__(self):
        super().__init__()
    
    def handle_response(self, response: requests.models.Response):

        if response is not None and response.status_code == 200:

            df = pd.DataFrame(response.json())

            return df

        return pd.DataFrame()
    
    def format_cnpj(self, cnpj):
        if len(cnpj) == 14:
            return cnpj[:2] + '.' + cnpj[2:5] + '.' + cnpj[5:8] + '/' + cnpj[8:12] + '-' + cnpj[12:]
        return cnpj

    
    def upload_to_tables(self, tipo_arquivo, df: pd.DataFrame, cnpj_fundo: str):

        upload_dict = {
            'liquidacao': UploadLiquidacao,
            'aquisicao': UploadAquisicao
        }

        # df.fillna(0, inplace=True)
        
        # print(df)
        uploader = upload_dict[tipo_arquivo]
        # print(f'Uploading to table {key}...')
        # df['cnpjFundo'] = cnpj_fundo.replace('.', '').replace('/', '').replace('-', '')
        print(f"O cnpj que vai ser uplodado é: {cnpj_fundo}")
        uploader(df, cnpj_fundo).upload_table()
    
    def handle(self, *args, **kwargs):
        
        yesterday = (datetime.today() - timedelta(1)).strftime(r"%Y-%m-%d")
        authentication_df = GetAccess(1).get_api_access()
        FREQ = 30
        
        tables_dict = {
            'aquisicao': ArquivoAquisicao,
            'liquidacao': ArquivoLiquidacao
        }
            
        print('Iterating through authentication dataframe...')

        for report_type in ('liquidacao', 'aquisicao'):
            for _, row in authentication_df.iterrows():
                cnpj_fundo = row['cnpj_fundo']
                token = row['token']
                login = row['login'] 
                handshake = row['handshake']
                
                date_column = 'data_pagamento' if report_type == 'liquidacao' else 'data_aquisicao'
                last_date = tables_dict[report_type].objects.filter(cnpj_fundo=cnpj_fundo).aggregate(max_date=Max(date_column))['max_date']
                
                if last_date is None:
                    last_date = pd.to_datetime('2023-01-01')

                last_date = last_date.strftime("%Y-%m-%d")

                start_date = datetime.strptime(last_date, '%Y-%m-%d').date()
                date_range = pd.date_range(start=start_date, end=yesterday, freq=f'{FREQ}D')
                date_range = list(map(lambda x: x.strftime('%Y-%m-%d'), date_range))

                for start_date in date_range:                    
                    
                    end_date = (pd.to_datetime(start_date) + timedelta(FREQ))
                    if end_date > datetime.today():
                        end_date = datetime.today()

                    print(report_type, cnpj_fundo, start_date, end_date.strftime("%Y-%m-%d"), handshake)
                    print(f'Calling Vortx API... {datetime.now().time()}')   
                    response = GetFundsTransactions(report_type, self.format_cnpj(cnpj_fundo), start_date, end_date.strftime("%Y-%m-%d"), handshake).get_transactions()
                    print(f'Data retrieved. {datetime.now().time()}')

                    if response is None or response.status_code != 200:
                        print(f'response is none {datetime.now().time()}')
                        pass
                    else:
                        print(f'Creating dataframe... {datetime.now().time()}')

                        if len(response.json()) > 0:
                            print(f"Uploading data... Dataframe have {len(response.json())} lines {datetime.now().time()}")
                            self.upload_to_tables(report_type, response.json(), cnpj_fundo)
                            print(f"Data uploaded {datetime.now().time()}")