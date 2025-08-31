from .models import CotasFundo, UserEvents, ArquivoAquisicao, ArquivoLiquidacao, ExtratoBanco
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from django.db.models import Max, Min
from .populate_classes import UploadContasPagar, UploadCotasAplicadas, UploadDisponibilidade, UploadFundoCotas, UploadContasReceber, UploadCompromissada, UploadBancoFundo, UploadExtratoBanco, UploadAquisicao, UploadLiquidacao
from .data_transformation import TransformFundosData, TransformBankExtract, TransformApiData
from .external_apis import GetFundoDataHistory, GetBankExtractHistory, GetFundsTransactions
from django.utils import timezone
from dashboard.constants import FUNDS_WITH_CCB
import requests

class UploadCotasData:
    
    def handle_response(self, response):

        if response is not None and response.status_code == 200:

            #print("Conditions where met, transforming data...")
            xlsx_url = response.json()['data']['getCarteiraXlsx']
            dict_df =  TransformFundosData().download_and_parse_xlsx(xlsx_url)

            return dict_df

        return {}
    
    def check_direito_creditorio(self, dict_df: dict):

        receber = dict_df['Receber']
        if 'Direito Creditório' not in receber[receber['nome'].isin(FUNDS_WITH_CCB)]['detalhes'].unique():
            print(f'Data: {self.date}')
            ccb_grouped = TransformApiData().renda_fixa_to_receber(dict_df)
            receber = pd.concat([receber, ccb_grouped], axis=0)

        return receber

    def upload_to_tables(self, date, dict_df: dict):
        self.date = date
        upload_dict = {
            'InfoGerais': UploadFundoCotas,
            'Pagar': UploadContasPagar, 
            'Receber': UploadContasReceber,
            'Disponibilidade': UploadDisponibilidade,
            'CotasAplicadas': UploadCotasAplicadas,
            'Compromissada': UploadCompromissada
        }

        cnpj_dict = dict_df['InfoGerais'].set_index('carteira')['cnpjFundo'].to_dict()
        receber_df = pd.DataFrame()
        for key in ['InfoGerais', 'Pagar', 'Receber', 'Disponibilidade', 'CotasAplicadas', 'Compromissada']:

            if key == 'Receber':
                df = self.check_direito_creditorio(dict_df)
            else:
                df = dict_df[key]

            df.fillna(0, inplace=True)

            if 'cnpjFundo' not in df.columns:
                df['cnpjFundo'] = df['carteira'].map(cnpj_dict)

            if 'dataAtual' not in df.columns:
                df['data'] = date
            
            if key == 'Receber':
                receber_df = pd.concat([df, receber_df], axis = 0)

            #print(df)
            uploader = upload_dict[key]
            df['cnpjFundo'] = df['cnpjFundo'].str.replace('.', '').str.replace('/', '').str.replace('-', '')
            print(f"O cnpj que vai ser uplodado é: {df['cnpjFundo'].unique()}")
            uploader(df).upload_table()

    def handle(self, cnpj, token, login, start_date=None):
                
        yesterday = (datetime.today() - timedelta(1)).strftime(r"%Y-%m-%d")
        
        last_date = CotasFundo.objects.filter(cnpj_fundo=cnpj).values('cnpj_fundo').annotate(max_date=Max('data'))[0]['max_date'].strftime("%Y-%m-%d")

        start_date = datetime.strptime(last_date, '%Y-%m-%d').date() 
        date_range = pd.date_range(start_date, yesterday, freq = '1D')
        date_range = list(map(lambda x: x.strftime('%Y-%m-%d'), date_range))
        
        if date_range:

            for date in date_range:

                response = GetFundoDataHistory(date, cnpj, token, login).get_xlsx_link()

                if response is None or response.json()['data']['getCarteiraXlsx'] == '':
                    print(f'Resposta não está retornando nada. O tipo de dado da resposta é {type(response)}')
                    pass
                else:
                    print('Reponse success')
                    dict_df = self.handle_response(response)

                    if len(dict_df) > 0:
                        print('Uploading to tables...')
                        self.upload_to_tables(date, dict_df)

class UploadExtratoBancoData:

    def __init__(self):
        super().__init__()

    def formatting_cnpj(self, cnpj: str):
        
        cnpj = cnpj[:2] + '.' + cnpj[2:]
        cnpj = cnpj[:6] + '.' + cnpj[6:]
        cnpj = cnpj[:10] + '/' + cnpj[10:]
        cnpj = cnpj[:15] + '-' + cnpj[15:]
        
        return cnpj
    
    def upload_to_tables(self, bank_extract_df, bank_info_df):

        UploadExtratoBanco(bank_extract_df).upload_table()
        UploadBancoFundo(bank_info_df).upload_table()


    def handle(self, cnpj, token, login):

        yesterday = (datetime.today() - timedelta(1)).strftime(r"%Y-%m-%d")

        start_date = ExtratoBanco.objects.filter(cnpj_fundo=cnpj).values('cnpj_fundo').annotate(max_date=Max('data'))[0]['max_date'].strftime("%Y-%m-%d")

        if start_date is None:
            start_date = '2022-01-01'

        cnpj_formated = self.formatting_cnpj(cnpj)

        json_response = GetBankExtractHistory(start_date, yesterday, cnpj_formated, token, login).get_bank_extract()

        if json_response is not None and json_response['data']['getExtratoFundo'] is not None:
            bank_extract_df, bank_info_df = TransformBankExtract(json_response, cnpj).create_final_df()
            self.upload_to_tables(bank_extract_df, bank_info_df)

class UploadTransactions():

    def __init__(self):
        super().__init__()
    
    def handle_response(self, response: requests.models.Response):

        if response is not None and response.status_code == 200:

            return response.json()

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

        uploader = upload_dict[tipo_arquivo]
        uploader(df, cnpj_fundo).upload_table()

    def handle(self, cnpj_fundo, handshake):
        
        yesterday = (datetime.today() - timedelta(1)).strftime(r"%Y-%m-%d")
        FREQ = 10
        
        tables_dict = {
            'aquisicao': ArquivoAquisicao,
            'liquidacao': ArquivoLiquidacao
        }

        for report_type in ('liquidacao', 'aquisicao'): 
                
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
                    
                print(f'Start and end date are: {start_date, end_date} for CNPJ {cnpj_fundo}. Uploading {report_type}')
                
                response = GetFundsTransactions(report_type, self.format_cnpj(cnpj_fundo), start_date, end_date.strftime("%Y-%m-%d"), handshake).get_transactions()

                if response is None or response.status_code != 200:
                    print('response is none')
                    pass
                else:
                    # df = self.handle_response(response)

                    if len(response.json()) > 0:
                        print(f"Uploading data... There are {len(response.json())} entries to upload.")
                        self.upload_to_tables(report_type, response.json(), cnpj_fundo)
                        print("Data uploaded")

class UserActivityLogger:

    def __init__(self, user, functionality, module, metadata=None):
        self.user = user.username
        self.functionality = functionality
        self.module = module
        self.metadata = metadata
        self.date = timezone.now()

    def populate_table(self):
        UserEvents.objects.create(
            user=self.user,
            date=self.date,
            functionality=self.functionality,
            module=self.module,
            metadata=self.metadata
        )