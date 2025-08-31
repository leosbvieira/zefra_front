from django.core.management.base import BaseCommand
from dashboard.models import ExtratoBanco, BancoFundo
from .populate_cotas_fundo import GetToken, StructureLoginInformation
import pandas as pd
from datetime import datetime, timedelta
import os
from django.contrib.auth.models import User
import requests
from django.db.models import Max

class GetBankExtractHistory(GetToken):

  def __init__(self, data_inicial, data_final, cnpj_formated, token, login):
     
     self.data_inicial = data_inicial
     self.data_final = data_final
     self.cnpj_formated = cnpj_formated
     self.token = token
     self.login = login

  def get_bank_extract(self):

    jwt_token = self.get_jwt_token(self.token, self.login)

    url = 'https://apis.vortx.com.br/frontier/graphql'

    query = '''
      query GetExtratoFundo($cnpjFundo: String, $dataInicial: Date, $dataFinal: Date) {
        getExtratoFundo(cnpjFundo: $cnpjFundo, dataInicial: $dataInicial, dataFinal: $dataFinal) {
          cnpjFundo
          dataInicial
          dataFinal
          saldoInicial
          saldoFinal
          dadosBancariosFundo {
            banco
            conta
            digito
            agencia
          }
          lancamentos {
            debito
            credito
            saldoInicial
            saldoFinal
            dataPosicao
            descricao
            detalhes
            tipo
            documento
            contraparte {
              banco
              agencia
              conta
            }
          }
        }
      }
    '''

    variables = {
        "cnpjFundo": self.cnpj_formated,
        "dataInicial": self.data_inicial,
        "dataFinal": self.data_final
    }

    json = {
        "query": query,
        "variables": variables
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}"
    }

    response = requests.post(url, json=json, headers=headers)

    if response.status_code == 200:
        return response.json()
    else:
        print(f"Erro na requisição: {response.status_code} - {response.text}")

class TransformBankExtract:
   
  def __init__(self, json_response, cnpj):

    self.json_response = json_response
    self.cnpj = cnpj

  def create_bank_extract_df(self):
    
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
  
  def create_bank_informations(self):
     
     data = pd.DataFrame(self.json_response['data']['getExtratoFundo'][0]['dadosBancariosFundo'], index=[0])
     data['cnpj_fundo'] = self.cnpj

     return data
  
  def create_final_df(self):

    extrato_df, contraparte_df = self.create_bank_extract_df()

    final_df = pd.merge(left = extrato_df, right = contraparte_df, left_index = True, right_index = True, how = 'left')
    final_df['cnpj_fundo'] = self.cnpj

    info_banco_df = self.create_bank_informations()

    return final_df, info_banco_df
  
class Command(BaseCommand):

  def __init__(self):
        super().__init__()

  def format_cnpj(self, cnpj):
    cnpj = cnpj[:2] + '.' + cnpj[2:]
    cnpj = cnpj[:6] + '.' + cnpj[6:]
    cnpj = cnpj[:10] + '/' + cnpj[10:]
    cnpj = cnpj[:-2] + '-' + cnpj[-2:]
    return cnpj      

  def handle(self, *args, **kwargs):

    extract_final_df = pd.DataFrame()
    bank_final_df = pd.DataFrame()

    yesterday = (datetime.today() - timedelta(1)).strftime(r"%Y-%m-%d")

    start_date = ExtratoBanco.objects.aggregate(max_date=Max('data'))['max_date']

    if not start_date:
        start_date = '2022-01-01'
    else:
        start_date = start_date.strftime(r"%Y-%m-%d")

    authentication_df = StructureLoginInformation().get_login_and_token_by_cnpj()
    
    for _, row in authentication_df.iterrows():

      cnpj = row['cnpj_fundo']
      token = row['token']
      login = row['login']
      cnpj_formated = self.format_cnpj(cnpj)

      json_response = GetBankExtractHistory(start_date, yesterday, cnpj_formated, token, login).get_bank_extract()
      if json_response is not None:
        bank_extract_df, bank_info = TransformBankExtract(json_response, cnpj).create_final_df()
        extract_final_df = pd.concat([extract_final_df, bank_extract_df], axis = 0)
        bank_final_df = pd.concat([bank_final_df, bank_info], axis = 0)

    extract_final_df.fillna(0, inplace=True)

    for col in ['debito', 'credito', 'saldoInicial', 'saldoFinal']:
       
       extract_final_df[col] = extract_final_df[col].astype(float)
       extract_final_df[col] = extract_final_df[col].round(4)

    print('Adding information to ExtratoBanco...')
    for _, row in extract_final_df.iterrows():

          documento = row['documento']
          cnpj = row['cnpj_fundo']
          date = pd.to_datetime(row['dataPosicao']).strftime(r"%Y-%m-%d")

          if not ExtratoBanco.objects.filter(data=date, documento=documento, cnpj_fundo=cnpj).exists():
              
              # Create a new instance of AssetPrice and save it to the database
              bank_extract = ExtratoBanco(
                  data=date,
                  documento=documento,
                  cnpj_fundo=cnpj,
                  saldo_inicial=row['saldoInicial'],
                  saldo_final=row['saldoFinal'],
                  debito=row['debito'],
                  credito=row['credito'],
                  descricao=row['descricao'],
                  detalhes=row['detalhes'],
                  tipo=row['tipo'],
                  banco_contraparte=row['banco'],
                  agencia_contraparte=row['agencia'],
                  conta_contraparte=row['conta']
              )

              bank_extract.save()
    
    print('Adding information to BancoFundo...')
    for _, row in bank_final_df.iterrows():
       
       banco = row['banco']
       conta = row['conta']
       digito = row['digito']
       agencia = row['agencia']
       cnpj_fundo = row['cnpj_fundo']

       if not BancoFundo.objects.filter(banco=banco, conta=conta, digito=digito, agencia=agencia).exists():
          
          bank_fund = BancoFundo(
                  cnpj_fundo=cnpj_fundo,
                  banco=banco,
                  conta=conta,
                  digito=digito,
                  agencia=agencia
              )

          bank_fund.save()