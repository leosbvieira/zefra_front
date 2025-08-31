from dashboard.upload_data import UploadCotasData, UploadTransactions, UploadExtratoBancoData
from dashboard.data_retriver import GetAccess
import pandas as pd 
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    
    def __init__(self):
        super().__init__()

    def get(self, request, *args, **kwargs):

        user_id = request.user.id
        print(f'User id: {user_id}')
        access_data = GetAccess(user_id).get_api_access()
        # Talvez vire adicionar uma lógica aqui para pegar as datas de cada fundo para passar para o UploadExtratoBancoData
        for _, row in access_data.iterrows():
            cnpj_fundo, token, login, handshake = row['cnpj_fundo'], row['token'], row['login'], row['handshake']
            UploadCotasData().handle(cnpj_fundo, token, login)
            UploadTransactions().handle(cnpj_fundo, handshake)

            for cnpj in cnpj_fundo:
                UploadExtratoBancoData().handle(cnpj, token, login)

        return HttpResponseRedirect(reverse('funds_overview'))