from django.urls import reverse
from .external_apis import GetFundoDataHistory
from .upload_data import UploadCotasData
from .models import CotasFundo, CotistasInfo, FundInfo, UserExtended
import numpy as np
import datetime 
from django.contrib.auth.models import User
import pandas as pd

class GetAccess:

    def __init__(self, user_id):
        self.user_id = user_id

    def check_superuser(self):

        is_superuser = User.objects.filter(id=self.user_id).values_list('is_superuser', flat=True).distinct()
        return is_superuser[0]
    
    def get_api_access(self):

        if self.check_superuser():
            access_data = FundInfo.objects.filter(user_id=self.user_id).values_list('cnpj_fundo', 'token', 'login', 'handshake').distinct()
            
            df = pd.DataFrame.from_records(access_data, columns=['cnpj_fundo', 'token', 'login', 'handshake'])

            return df
        
        else:
            superuser = UserExtended.objects.filter(user_id=self.user_id).values_list('created_by_id', flat=True).distinct()
            print(f"Superuser id: {superuser[0]}")
            query_result = FundInfo.objects.filter(user_id=superuser[0]).values_list('cnpj_fundo', 'token', 'login', 'handshake').distinct()

            df = pd.DataFrame.from_records(query_result, columns=['cnpj_fundo', 'token', 'login', 'handshake'])

            return df

class GetCarteirasInfo:

    def __init__(self):
        pass

    def get_user_cnpjs(self, request):

        access = GetAccess(user_id=request.user.id)
        df_access = access.get_api_access()
        user_cnpjs = df_access['cnpj_fundo'].unique()
        return user_cnpjs

    def get_unregistered_cotistas(self, request):
    
        user_cnpjs = self.get_user_cnpjs(request)
        cotas_fundo = CotasFundo.objects.filter(cnpj_fundo__in=user_cnpjs).values_list('carteira', flat=True).distinct()
        missing_carteiras = [carteira for carteira in cotas_fundo if not CotistasInfo.objects.filter(carteira=carteira).exists()]
        return missing_carteiras
    
    def get_unregistered_cotistas_info(self, request):

        unregistered_cotistas = self.get_unregistered_cotistas(request)
        filtered_cotas = CotasFundo.objects.filter(carteira__in=unregistered_cotistas)
        print(f'Filtered cotas é: {filtered_cotas}')
        result_dict = {}
        for cotas in filtered_cotas:
            print(f'cotas é: {cotas} and data is: {filtered_cotas}')
            result_dict[cotas.nome] = [cotas.cnpj_fundo, cotas.carteira]

        print(f'result_dict: {result_dict}')
        return result_dict
    
    def get_registered_cotistas_info(self, request):

        user_cnpjs = self.get_user_cnpjs(request)

        registered_cotistas = CotistasInfo.objects.filter(cnpj_fundo__in=user_cnpjs).values('nome', 'tipo_cotista')
        registered_cotistas = {item['nome']: item['tipo_cotista'] for item in registered_cotistas}
        return dict(registered_cotistas)

    def get_cotas_from_api(cnpj, token, login, ultima_data):

        if ultima_data is None:
            last_working_day = np.busday_offset(datetime.today().strftime(r"%Y-%m-%d"), offsets=-1, roll='backward').astype('M8[D]').astype(datetime)
        elif not np.is_busday(ultima_data):
            last_working_day = np.busday_offset(ultima_data, offsets=-1, roll='backward').astype('M8[D]').astype(datetime)

        last_working_day = last_working_day.strftime("%Y-%m-%d")

        data_link = GetFundoDataHistory(last_working_day, cnpj, token, login).get_xlsx_link()
        data_dict = UploadCotasData().handle_response(data_link)
        
        cotistas_dict = {}
        for _, row in data_dict['InfoGerais'].iterrows():
            nome = row['nome']
            cnpj_fundo = row['cnpj_fundo']
            carteira = row['carteira']
            cotistas_dict[nome] = [cnpj_fundo, carteira]

        return cotistas_dict