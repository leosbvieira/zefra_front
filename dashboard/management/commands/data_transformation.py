from dashboard.models import ExtratoBanco, CotasFundo
import pandas as pd
from django.apps import apps
from django.core.management.base import BaseCommand
from dashboard.constants import AMORTIZATION_STRS_LIST
from .mapping_carteira_level import Categorize
from django.db.models import Max
import numpy as np

class Command(BaseCommand):

    def __init__(self):
        self.cnpj = '34521670000175'
        self.carteira = 3208
        super().__init__()
    
    def calculate_rentability(self, df):    

        cotas_df = df[df.cnpj_fundo == self.cnpj][['data', 'carteira', 'cnpj_fundo', 'categoria', 'nome', 'valor_cota', 'quantidade_cotas', 'amortizacao_total']].sort_values('data')
        cotas_df.loc[:, 'amortizacao_cota'] = cotas_df['amortizacao_total']/cotas_df['quantidade_cotas'] # Amortização por cota
        cotas_df.loc[:, 'amortizacao_cota_shift'] = cotas_df['amortizacao_cota'].shift(-1).fillna(0) 
        ## Na linha de baixo, caso seja resgate e nao amortizacao, nao vamos somar a amorização.
        cotas_df.loc[:, 'valor_cota_ajustado'] = cotas_df['valor_cota'] + cotas_df['amortizacao_cota_shift'] 
        cotas_df.loc[:, 'valor_cota_ajustado_shift'] = cotas_df['valor_cota_ajustado'].shift()
        cotas_df['valor_cota_ajustado_shift'] = cotas_df['valor_cota_ajustado_shift'].replace({0: np.nan})
        # print(f"Valor cota ajustado shift: {cotas_df.head()}")
        cotas_df.loc[:, 'variacao_ajustada_acumulada'] = (cotas_df['valor_cota']/cotas_df['valor_cota_ajustado_shift']) 
        # print(f"Variacao ajustada acumulada: {cotas_df.head()}")
        cotas_df.loc[:, 'variacao_ajustada_acumulada_shift'] = cotas_df['variacao_ajustada_acumulada'].shift(1).fillna(1)
        # print(f"Variacao ajustada acumulada shift: {cotas_df.head()}")
        cotas_df.loc[:, 'rentabilidade_acumulada_periodo'] = ((cotas_df['variacao_ajustada_acumulada']*cotas_df['variacao_ajustada_acumulada_shift']) - 1).fillna(0)
        return cotas_df

    def handle(self, *args, **kwargs):

        cotas_data = CotasFundo.objects.filter(cnpj_fundo=self.cnpj, carteira=self.carteira).values()
        fundo_cotas = pd.DataFrame.from_records(cotas_data)
        
        extrato_data = ExtratoBanco.objects.filter(cnpj_fundo=self.cnpj).values()
        extrato_banco = pd.DataFrame.from_records(extrato_data)

        fundo_cotas, extrato_banco = Categorize().categorize_extract_and_carteira(fundo_cotas, extrato_banco)

        amortizations = extrato_banco[extrato_banco.descricao.isin(AMORTIZATION_STRS_LIST)]
        amortizations_by_fund_day = amortizations.groupby(['cnpj_fundo', 'data', 'categoria']).debito.sum().reset_index()

        amortization_df = pd.merge(left = fundo_cotas, right = amortizations_by_fund_day, on = ['cnpj_fundo', 'data', 'categoria'], how = 'left')
        
        amortization_df.rename({'debito':'amortizacao_total'}, axis = 1, inplace = True)
        amortization_df = self.calculate_rentability(amortization_df)
        #print(amortizations_by_fund_day)
        
        print(amortization_df[['data', 'carteira', 'categoria', 'quantidade_cotas', 'valor_cota', 'amortizacao_total', 'amortizacao_cota', 'amortizacao_cota_shift', 'valor_cota_ajustado', 'valor_cota_ajustado_shift', 'variacao_ajustada_acumulada', 'variacao_ajustada_acumulada_shift', 'rentabilidade_acumulada_periodo']].head(50))
        amortization_df[['data', 'carteira', 'categoria', 'quantidade_cotas', 'valor_cota', 'amortizacao_total', 'amortizacao_cota', 'amortizacao_cota_shift', 'valor_cota_ajustado', 'valor_cota_ajustado_shift', 'variacao_ajustada_acumulada', 'variacao_ajustada_acumulada_shift', 'rentabilidade_acumulada_periodo']].to_csv('rentabilidade_acumulada_periodo.csv')




