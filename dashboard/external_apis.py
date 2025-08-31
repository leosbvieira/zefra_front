import requests
from bcb import sgs
from .models import CotasFundo

class GetToken:

    def get_jwt_token(self, token, login):
        url = 'https://apis.vortx.com.br/vxlogin/api/user/AuthUserApi'
        data = {'token': token, 'login': login}
        response = requests.post(url, json=data)

        if response.status_code == 401:
            print('Informações de acesso a API estão inválidas.')

        jwt_token = response.json()['token']
        return jwt_token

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

class GetFundoDataHistory(GetToken):

    def __init__(self, data: str, cnpj_lista: list, token: str, login: str):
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
                print(f'O url foi recuperado')
                return response
        
        else:
            print(f"Erro {response.status_code}. {response.text}")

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


class GetAssetPrice:
    
    def __init__(self, start_date, end_date, asset='cdi'):
        self.asset = asset
        self.start_date = start_date
        self.end_date = end_date

    def filter_dates(self):
        
        valid_dates = CotasFundo.objects.filter(data__range=(self.start_date, self.end_date)).values_list('data', flat=True).distinct()
        return list(valid_dates)
        
    def get_asset_data(self):
        
        asset_ts = sgs.get({self.asset:432}, start='2010-01-01')
        valid_dates = self.filter_dates()
        asset_ts = asset_ts[asset_ts.index.isin(valid_dates)]
        return asset_ts            