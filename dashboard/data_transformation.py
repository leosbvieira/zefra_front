from dashboard.models import CotasFundo, FundInfo
import pandas as pd
import os
import requests
from django.db.models import Subquery, OuterRef
import json
from datetime import datetime
import re


class StructureLoginInformation:

    def __init__(self):
        pass

    def create_lists_with_authentication(self) -> pd.DataFrame:

        data = FundInfo.objects.values()
        df = pd.DataFrame.from_records(data)

        return df
    
    def get_login_and_token_by_cnpj(self) -> pd.DataFrame:

        df = self.create_lists_with_authentication()
        #df = df[df['cnpj_fundo'] == '34508357000105']
        return df

class TransformFundosData:

    def __init__(self):
        pass

    def download_and_parse_xlsx(self, url) -> dict:

        response = requests.get(url)
        with open('temp.xlsx', 'wb') as file:
            file.write(response.content)
        
        dict_df = pd.read_excel('temp.xlsx', sheet_name=None)
        os.remove('temp.xlsx')
        
        return dict_df
    
class TransformBankExtract:
   
  def __init__(self, json_response, cnpj):

    self.json_response = json_response
    self.cnpj = cnpj

  def create_bank_extract_df(self) -> pd.DataFrame:
    
    response_list = self.json_response['data']['getExtratoFundo']

    contraparte_df = pd.DataFrame()
    data = pd.DataFrame()

    for i in range(len(response_list)-1):

      if len(data) > 0:
        temp_response_df = pd.DataFrame(response_list[i]['lancamentos'])
        temp_response_df.index = temp_response_df.index + data.index.max()
        
      else:
        temp_response_df = pd.DataFrame(response_list[i]['lancamentos'])

      data = pd.concat([data, temp_response_df], axis = 0)

      for idx, row in temp_response_df.iterrows():
        dic = row['contraparte']
        if dic is not None:
          temp_df = pd.DataFrame(dic, index = [idx])
          contraparte_df = pd.concat([contraparte_df, temp_df], axis = 0)  
        else:
          pass

    return data, contraparte_df
  
  def create_bank_informations(self) -> pd.DataFrame:
     
     data = pd.DataFrame(self.json_response['data']['getExtratoFundo'][0]['dadosBancariosFundo'], index=[0])
     data['cnpj_fundo'] = self.cnpj

     return data
  
  def create_final_df(self) -> pd.DataFrame:

    extrato_df, contraparte_df = self.create_bank_extract_df()

    final_df = pd.merge(left = extrato_df, right = contraparte_df, left_index = True, right_index = True, how = 'left')
    final_df['cnpj_fundo'] = self.cnpj

    info_banco_df = self.create_bank_informations()
    final_df.fillna(0, inplace=True)
    info_banco_df.fillna(0, inplace=True)

    return final_df, info_banco_df
  
class GetCarteiraNome:

    def __init__(self, carteira=None):

        self.carteira = carteira

    def transform_carteira_to_nome(self) -> dict:
        subquery = CotasFundo.objects.filter(carteira=OuterRef('carteira')).order_by('-data')

        results = CotasFundo.objects.values('carteira').annotate(
            latest_nome=Subquery(subquery.values('nome')[:1])
        )
        
        nome_carteira_dict = {item['carteira']: item['latest_nome'] for item in results}
        return nome_carteira_dict
    
    def transform_cnpj_to_nome(self) -> dict:
        subquery = FundInfo.objects.filter(cnpj_fundo=OuterRef('cnpj_fundo'))

        results = FundInfo.objects.values('cnpj_fundo').annotate(
            latest_nome=Subquery(subquery.values('nome_fundo'))
        )

        cnpj_nome_dict = {item['cnpj_fundo']: item['latest_nome'] for item in results}
        
        return cnpj_nome_dict
    
    def transform_nome_to_cnpj(self) -> dict:

        subquery = FundInfo.objects.filter(cnpj_fundo=OuterRef('cnpj_fundo'))

        results = FundInfo.objects.values('cnpj_fundo').annotate(
            latest_nome=Subquery(subquery.values('nome_fundo'))
        )

        nome_cnpj_dict = {item['latest_nome']: item['cnpj_fundo'] for item in results}
        
        return nome_cnpj_dict
    
    def transform_cnpj_to_carteira(self, cnpj) -> dict:
        cnpj_carteira_dict = {}
        unique_pairs = CotasFundo.objects.filter(cnpj_fundo=cnpj).values('cnpj_fundo', 'carteira').distinct()

        for pair in unique_pairs:
            cnpj = pair['cnpj_fundo']
            carteira = pair['carteira']

            if cnpj in cnpj_carteira_dict:
                cnpj_carteira_dict[cnpj].append(carteira)
            else:
                cnpj_carteira_dict[cnpj] = [carteira]

        return cnpj_carteira_dict
    
class CurrencyFormatter:
    
    def format_currency(self, value) -> str:
        
        if isinstance(value, (float, int)):
            formatted_number = '{:,.2f}'.format(abs(value)).replace(",", " ").replace(".", ",").replace(" ", ".")
            return f'${formatted_number}' if value >= 0 else f'-${formatted_number}'

    def format_currency_list(self, values_list) -> list:
        
        if isinstance(values_list, list):
            currency_list = map(lambda x: self.format_currency(x), values_list)
            return currency_list        
    
    def format_values_to_million(self, values) -> list:
        formatted_values = []
        for value in values:
            # Convert values to millions with one decimal place
            value_in_millions = value / 1_000_000
            formatted_value = f"${value_in_millions:.1f}M"
            formatted_values.append(formatted_value)
            
        return formatted_values

class JsonSerializer:

    def json_serial(self, obj):
        """JSON serializer for objects not serializable by default json code"""
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError("Type not serializable")
    
class TransformApiData:

    def renda_fixa_to_receber(self, dict_df) -> pd.DataFrame:

        renda_fixa = dict_df['RendaFixa']
        
        if 'CCB' in renda_fixa.tipo.unique():
        
            ccb = renda_fixa[renda_fixa['tipo'].str.strip() == 'CCB'][['carteira', 'nome', 'tipo', 'mercadoAtual']]
            ccb_grouped = ccb.groupby(['carteira', 'nome', 'tipo'])['mercadoAtual'].sum().reset_index()
            ccb_grouped['detalhes'] = 'Direito Creditório'
            ccb_grouped.columns = ['carteira', 'nome', 'valReceb', 'valor', 'detalhes']
            return ccb_grouped
        
class ZeroDataFrame:

    def __init__(self, cnpj):
        self.cnpj = cnpj

    def create_dataframe_with_zeros(self) -> pd.DataFrame:
            
            carteiras = GetCarteiraNome().transform_cnpj_to_carteira(self.cnpj)
            zero_df = pd.DataFrame({'carteira': carteiras[self.cnpj], 'valor': [0] * len(carteiras[self.cnpj])})
            return zero_df
    
class FormatDataToUpload:

    def __init__(self):
        pass 

    def remove_non_numeric(self, value):

        return re.sub(r"[^0-9]", '', value)

    def format_installments(self, installment: str, cedente: str):

        if cedente == 'BANCO MAXIMA S.A.':
            return self.remove_non_numeric(installment[2:])

        else:
            return int(self.remove_non_numeric(installment.split('-')[-1]))      
    
    def format_cnpj(self, cnpj) -> str:
        if len(cnpj) == 14:
            return cnpj[:2] + '.' + cnpj[2:5] + '.' + cnpj[5:8] + '/' + cnpj[8:12] + '-' + cnpj[12:]
        return cnpj

class DocumentFormatter:

    def __init__(self, raw_string: str):

        self.raw_string = ''.join(filter(str.isdigit, raw_string)) 

        self.formatted_document = self._format_document()

    def _format_document(self) -> str:

        length = len(self.raw_string)

        if length == 11:

            return self._format_cpf()

        elif length == 14:

            return self._format_cnpj()

    def _format_cpf(self) -> str:

        return f"{self.raw_string[:3]}.{self.raw_string[3:6]}.{self.raw_string[6:9]}-{self.raw_string[9:]}"

    def _format_cnpj(self) -> str:

        return (
            f"{self.raw_string[:2]}.{self.raw_string[2:5]}.{self.raw_string[5:8]}/"

            f"{self.raw_string[8:12]}-{self.raw_string[12:]}"
        )

    def get_formatted_document(self) -> str:

        return self.formatted_document