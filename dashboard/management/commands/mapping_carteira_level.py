from dashboard.models import ExtratoBanco, CotasFundo
import pandas as pd
from django.apps import apps
from django.core.management.base import BaseCommand
from dashboard.constants import AMORTIZATION_STRS_LIST


class Categorize:

    def categorize_extract_and_carteira(self, fundo_cotas, extrato_banco):  


        amortizacao_cat = dict(zip(AMORTIZATION_STRS_LIST, ['senior'] * len(AMORTIZATION_STRS_LIST)))
        carteira_cat = {3207: 'senior', 3208: 'sub', 1980: 'senior'}

        fundo_cotas['categoria'] = fundo_cotas['carteira'].map(carteira_cat)
        extrato_banco['categoria'] = extrato_banco['descricao'].map(amortizacao_cat)

        return fundo_cotas, extrato_banco
    
