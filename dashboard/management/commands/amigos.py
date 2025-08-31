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
from dashboard.views import UpdateDatabaseView
from django.urls import reverse
from django.http import HttpResponse, JsonResponse, HttpResponseNotFound, HttpResponseRedirect, JsonResponse, HttpResponseForbidden
from dashboard.upload_data import UploadCotasData, UploadExtratoBancoData, UserActivityLogger, UploadTransactions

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
        return df



class Command(BaseCommand):
    
    def __init__(self):
        super().__init__()
        
    def handle(self, *args, **kwargs):
        print('Calling update database view...')
        print(f'Getting user access...')
        access_data = FundInfo.objects.values_list('cnpj_fundo', 'token', 'login', 'handshake').distinct()
        access_data = pd.DataFrame.from_records(access_data, columns=['cnpj_fundo', 'token', 'login', 'handshake'])
        # Talvez vire adicionar uma lógica aqui para pegar as datas de cada fundo para passar para o UploadExtratoBancoData
        for _, row in access_data.iterrows():
            cnpj_fundo, token, login, handshake = row['cnpj_fundo'], row['token'], row['login'], row['handshake']
            print("Uploading Cotas...")
            UploadCotasData().handle(cnpj_fundo, token, login)
            print("Uploading transactions...")
            UploadTransactions().handle(cnpj_fundo, handshake)

            for cnpj in cnpj_fundo:
                print("Uploading Extrato Banco...")
                UploadExtratoBancoData().handle(cnpj, token, login)

        return HttpResponseRedirect(reverse('funds_overview'))

    # def __init__(self):
    #     super().__init__()
    
    # def handle_response(self, response: requests.models.Response):

    #     if response is not None and response.status_code == 200:

    #         print('Creating dataframe...')
    #         df = pd.DataFrame(response.json())

    #         return df

    #     return pd.DataFrame()
    
    # def format_cnpj(self, cnpj):
    #     if len(cnpj) == 14:
    #         return cnpj[:2] + '.' + cnpj[2:5] + '.' + cnpj[5:8] + '/' + cnpj[8:12] + '-' + cnpj[12:]
    #     return cnpj

    
    # def upload_to_tables(self, tipo_arquivo, df: pd.DataFrame, cnpj_fundo: str):

    #     upload_dict = {
    #         'liquidacao': UploadLiquidacao,
    #         'aquisicao': UploadAquisicao
    #     }

    #     # df.fillna(0, inplace=True)
        
    #     # print(df)
    #     uploader = upload_dict[tipo_arquivo]
    #     # print(f'Uploading to table {key}...')
    #     # df['cnpjFundo'] = cnpj_fundo.replace('.', '').replace('/', '').replace('-', '')
    #     # print(f"O cnpj que vai ser uplodado é: {df['cnpjFundo'].unique()}")
    #     uploader(df, cnpj_fundo).upload_table()

    # def handle(self, *args, **kwargs):
        
    #     yesterday = (datetime.today() - timedelta(1)).strftime(r"%Y-%m-%d")
    #     authentication_df = GetAccess(1).get_api_access()

    #     tables_dict = {
    #         'aquisicao': ArquivoAquisicao,
    #         'liquidacao': ArquivoLiquidacao
    #     }
            
    #     print(f"Calling API... {datetime.now().time()}")
           
    #     response = GetFundsTransactions('liquidacao', self.format_cnpj('34508357000105'), '2023-09-21', '2023-12-20', 'V2Fl549993VYyl5wsDm0').get_transactions()
        
    #     print(f'Data retrived. {datetime.now().time()}')
    #     if response is None or response.status_code != 200:
    #         print(f'response is none {datetime.now().time()}')
    #         pass
    #     else:
    #         print(f'Handling response... {datetime.now().time()}. There are {len(response.json())} values.')
    #         df = response.json()

    #         if len(df) > 0:
    #             print(f"O dataframe a ser uplodado tem {len(df)} linhas {datetime.now().time()}")
    #             self.upload_to_tables('liquidacao', df, '34508357000105')
    #             print(f"Data uploaded {datetime.now().time()}")