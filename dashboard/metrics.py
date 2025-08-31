from dashboard.models import ExtratoBanco, CotasFundo, Disponibilidade, Receber, Pagar, Compromissada, FundInfo, ArquivoAquisicao, ArquivoLiquidacao
from dashboard.data_transformation import GetCarteiraNome, ZeroDataFrame, CurrencyFormatter
import pandas as pd
from django.core.exceptions import ValidationError
from django.apps import apps
from django.core.management.base import BaseCommand
from dashboard.constants import AMORTIZATION_STRS_LIST
from django.db.models import Max, Subquery, OuterRef, Sum, DecimalField, ExpressionWrapper, F, Min, Model
import numpy as np
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Type
from .external_apis import GetAssetPrice
from django.db import models
from django.db.models.functions import TruncMonth, Coalesce, TruncWeek, TruncDay

class Categorize:

    def categorize_extract_and_carteira(self, fundo_cotas: pd.DataFrame, extrato_banco: pd.DataFrame):  
        
        amortizacao_transacoes = extrato_banco[extrato_banco['descricao'].str.lower().str.contains('pgto')]['descricao'].unique()
        amortizacao_cat = dict(zip(amortizacao_transacoes, ['senior'] * len(amortizacao_transacoes)))
        carteira_cat = {'3207': 'senior', '3208': 'sub', '1980': 'senior', '1400': 'sub', '1401': 'mez', '1402': 'senior'}
        
        fundo_cotas['categoria'] = fundo_cotas['carteira'].map(carteira_cat)
        extrato_banco['categoria'] = extrato_banco['descricao'].map(amortizacao_cat)

        return fundo_cotas, extrato_banco

class CalculateAssetRentability:

    def __init__(self, start_date, end_date, asset='cdi'):
        self.start_date, self.end_date, self.asset = start_date, end_date, asset

    def fix_year_month(self, year_month: str):

        if len(year_month) == 6:
            return year_month[:5] + '0' + year_month[5:]
        else:
            return year_month

    def calculate_acummulated_rentability(self):

        asset_ts = GetAssetPrice(self.start_date, self.end_date, self.asset).get_asset_data()
        asset_ts_percent = asset_ts/100
        asset_rentability = (((1 + asset_ts_percent)**(1/252)).cumprod()) - 1
        
        return asset_rentability
    
    def calculate_monthly_rentability(self):

        asset_ts = GetAssetPrice(self.start_date, self.end_date, self.asset).get_asset_data().reset_index()
        asset_ts['year_month'] = pd.to_datetime(asset_ts['Date']).dt.year.astype(str) + '/' + pd.to_datetime(asset_ts['Date']).dt.month.astype(str)

        asset_ts['year_month'] = asset_ts['year_month'].apply(self.fix_year_month)
        asset_ts['asset_ts_percent'] = asset_ts[self.asset]/100
        asset_ts['rentability'] = ((1 + asset_ts['asset_ts_percent'])**(1/252)) 

        first_day = asset_ts.groupby('year_month')['Date'].min().values
        first_day = list(map(lambda x: str(x), first_day))

        for idx, row in asset_ts.iterrows():

            if row['Date'].strftime(r'%Y-%m-%d') in first_day:
                asset_ts.loc[idx, 'rentability'] = 1

        asset_ts['rentability'] = asset_ts['rentability'].astype(float)

        asset_ts['rentabilidade_acumulada_mes'] = asset_ts.groupby('year_month')['rentability'].cumprod() - 1
        asset_ts['rentabilidade_acumulada_mes'] = asset_ts['rentabilidade_acumulada_mes'] 

        last_day = asset_ts.groupby('year_month')['Date'].max().reset_index()

        monthly_rentability = pd.merge(left = asset_ts, right = last_day, on=['Date', 'year_month'])
        return monthly_rentability


class RentabilityMetrics:

    def __init__(self):
        pass
    
    def fix_year_month(self, year_month: str):

        if len(year_month) == 6:
            return year_month[:5] + '0' + year_month[5:]
        else:
            return year_month

    def calculate_acumulate_rentability(self, df: pd.DataFrame):    

        cotas_df = df[['data', 'carteira', 'cnpj_fundo', 'categoria', 'nome', 'valor_cota', 'quantidade_cotas', 'amortizacao_total']].sort_values('data')
        cotas_df.loc[:, 'amortizacao_cota'] = cotas_df['amortizacao_total']/cotas_df['quantidade_cotas']
        cotas_df['amortizacao_cota'] = cotas_df['amortizacao_cota'].fillna(0)
        cotas_df.loc[:, 'valor_cota_ajustado'] = cotas_df['valor_cota'] + cotas_df['amortizacao_cota'] 
        cotas_df['valor_cota_ajustado'] = cotas_df['valor_cota_ajustado']
        cotas_df['valor_cota_ajustado_shift'] = cotas_df['valor_cota_ajustado'].shift(-1).astype(float)
        cotas_df['valor_cota'] = cotas_df['valor_cota'].astype(float).round(4)
        cotas_df['variacao_ajustada_acumulada'] = np.where(cotas_df['valor_cota'] != 0, (cotas_df['valor_cota_ajustado_shift'] / cotas_df['valor_cota']) - 1, 0)
        cotas_df.loc[:, 'variacao_ajustada_acumulada_shift'] = cotas_df['variacao_ajustada_acumulada'].shift(1).fillna(0) + 1
        cotas_df.loc[:, 'rentabilidade_acumulada_periodo'] = ((cotas_df['variacao_ajustada_acumulada_shift']).cumprod()) - 1
        cotas_df.iloc[0, -1] = 0

        return cotas_df
    
    def calculate_year_monthly_rentability(self, acumulated_rentability_df: pd.DataFrame):

        df = self.calculate_acumulate_rentability(acumulated_rentability_df)
        df['year_month'] = pd.to_datetime(df['data']).dt.year.astype(str) + '/' + pd.to_datetime(df['data']).dt.month.astype(str)

        df['year_month'] = df['year_month'].apply(self.fix_year_month)

        first_day = df.groupby('year_month')['data'].min().values
        first_day = list(map(lambda x: x.strftime('%Y-%m-%d'), first_day))

        for idx, row in df.iterrows():

            if row['data'].strftime(r'%Y-%m-%d') in first_day:
                df.loc[idx, 'variacao_ajustada_acumulada_shift'] = 1
        
        df['variacao_ajustada_acumulada_total'] = df['variacao_ajustada_acumulada_shift'].astype(float) 

        df['rentabilidade_acumulada_mes'] = df.groupby('year_month')['variacao_ajustada_acumulada_total'].cumprod() - 1
        df['rentabilidade_acumulada_mes'] = df['rentabilidade_acumulada_mes'] 

        last_day = df.groupby('year_month')['data'].max().reset_index()

        monthly_rentability = pd.merge(left = df, right = last_day, on=['data', 'year_month'])
        return monthly_rentability

class PreprocessExtratoAndCotas:

    def __init__(self, carteira, start_date = None, end_date = None, year = None, cnpj = None):
        self.cnpj, self.carteira = cnpj, carteira
        self.start_date, self.end_date, self.year = start_date, end_date, year

    def merge_extrato_and_cotas(self):

        if self.end_date is not None and self.start_date is not None:
            
            try:
                cotas_data = CotasFundo.objects.filter(carteira=self.carteira, data__range=(self.start_date, self.end_date)).values()
                fundo_cotas = pd.DataFrame.from_records(cotas_data)
                self.cnpj = fundo_cotas['cnpj_fundo'].unique()[0]
                extrato_data = ExtratoBanco.objects.filter(cnpj_fundo=self.cnpj, data__range=(self.start_date, self.end_date)).values()
                extrato_banco = pd.DataFrame.from_records(extrato_data)
            except:
                return pd.DataFrame()

        else:
            try:
                cotas_data = CotasFundo.objects.filter(carteira=self.carteira, data__year=self.year).values()
                fundo_cotas = pd.DataFrame.from_records(cotas_data)
                self.cnpj = fundo_cotas['cnpj_fundo'].unique()[0]
                extrato_data = ExtratoBanco.objects.filter(cnpj_fundo=self.cnpj, data__year=self.year).values()
                extrato_banco = pd.DataFrame.from_records(extrato_data)
            except:
                return pd.DataFrame()

        fundo_cotas, extrato_banco = Categorize().categorize_extract_and_carteira(fundo_cotas, extrato_banco)

        amortizations = extrato_banco[(extrato_banco['descricao'].str.lower().str.contains('pgto')) | (extrato_banco['descricao'].str.contains('PGTO'))]
        amortizations_by_fund_day = amortizations.groupby(['cnpj_fundo', 'data', 'categoria'])['debito'].sum().reset_index()
        amortization_df = pd.merge(left = fundo_cotas, right = amortizations_by_fund_day, on = ['cnpj_fundo', 'data', 'categoria'], how = 'left')
        
        amortization_df.rename({'debito':'amortizacao_total'}, axis = 1, inplace = True)
        amortization_df['amortizacao_total'] = abs(amortization_df['amortizacao_total'])
        return amortization_df

class FundsOverViewPlot:

    def __init__(self, cnpj=None, data=None):
        self.cnpj = cnpj
        self.data = data

    def get_cotas_fundo(self):
        cotas_fundo = list(CotasFundo.objects.filter(cnpj_fundo=self.cnpj, data=self.data).values('cnpj_fundo', 'carteira', 'nome', 'data', 'pl'))
        cotas_fundo = pd.DataFrame(cotas_fundo)
        return cotas_fundo
    
    def calculate_cotas_proportion(self):
        quotes_funds = self.get_cotas_fundo()
        total_pl = quotes_funds.groupby(['cnpj_fundo', 'data'])['pl'].sum().reset_index(name='total_pl')
        quotes_proportion = pd.merge(quotes_funds, total_pl, on=['cnpj_fundo', 'data'])
        quotes_proportion['pl_quota_proportion'] = quotes_proportion['pl'] / quotes_proportion['total_pl']
        pl_formated = CurrencyFormatter().format_values_to_million(quotes_proportion['pl'])
        return quotes_proportion['pl_quota_proportion'].values, quotes_proportion['nome'].values, pl_formated

class LiquidationAcquisitionMetrics:
    
    def __init__(self, metric_table: models.Model, cnpj: str, granularity: str):
        self.metric_table = metric_table 
        self.cnpj = cnpj
        self.granularity = granularity
        self.granularity_dict = {
            'daily': [TruncDay, '%Y-%m-%d'],
            'weekly': [TruncWeek, '%Y-%m-%d'],
            'monthly':[TruncMonth, '%Y-%m']
        }
        
    def calculate_transactions(self):
        
        if self.granularity not in ('daily', 'monthly', 'weekly'):
                raise ValueError("Please, select a valid date granularity.")
            
        if self.metric_table._meta.db_table == 'liquidacao':
            
            liquidacao = (ArquivoLiquidacao.objects.filter(cnpj_fundo=self.cnpj)
                        .annotate(date=self.granularity_dict[self.granularity][0]('data_vencimento'))
                        .values('date')
                        .annotate(total_pagamento=Sum('valor_pagamento'))
                        .annotate(total_nominal=Sum('valor_nominal'))
                        .order_by('date'))
            
            dates = ArquivoLiquidacao.objects.filter(cnpj_fundo=self.cnpj).aggregate(
                min_date=Min('data_pagamento'),
                max_date=Max('data_pagamento')
            )
            
            min_date, max_date = dates['min_date'], dates['max_date']
            
            date_values = [entry['date'].strftime(self.granularity_dict[self.granularity][1]) for entry in liquidacao]
            payment_values = [round(entry['total_pagamento'], 2) for entry in liquidacao]
            nominal_values = [round(entry['total_nominal'], 2) for entry in liquidacao]
            total_complience = np.array(payment_values)/np.array(nominal_values)
            total_complience[total_complience > 1] = 1

            return date_values, payment_values, total_complience, min_date, max_date

        elif self.metric_table._meta.db_table == 'aquisicao':
            
            aquisicao = (ArquivoAquisicao.objects.filter(cnpj_fundo=self.cnpj)
                        .annotate(date=self.granularity_dict[self.granularity][0]('data_aquisicao'))
                        .values('date')
                        .annotate(total_compras=Sum('valor_aquisicao'))
                        .order_by('date'))
            
            dates = ArquivoAquisicao.objects.filter(cnpj_fundo=self.cnpj).aggregate(
                min_date=Min('data_aquisicao'),
                max_date=Max('data_aquisicao')
            )
            
            min_date, max_date = dates['min_date'], dates['max_date']
            
            date_values = [entry['date'].strftime(self.granularity_dict[self.granularity][1]) for entry in aquisicao]
            acquisition_values = [round(entry['total_compras'], 2) for entry in aquisicao]
            
            return date_values, acquisition_values, min_date, max_date
            
        else:
            raise ValueError("You need to pass an acquisition or liquidation model.")
            

class FundsOverviewMetrics:
    
    def __init__(self, cnpj_fundos=None, cnpj=None, date=None):

        self.cnpj_fundos = cnpj_fundos
        self.cnpj = cnpj
        self.date = date

    def create_cnpj_fundo_last_date_map(self, data):
        
        self.cnpj_fundo_last_date_map = {}
        for record in data:
            cnpj_fundo = record['cnpj_fundo']
            date = record['data']
            self.cnpj_fundo_last_date_map[cnpj_fundo] = date

    def get_data(self, model: Type[Model]):

        if self.cnpj is None:
           
            subquery = CotasFundo.objects.filter(
                cnpj_fundo=OuterRef('cnpj_fundo')
            ).order_by('-data').values('data')[:1]

            
            data = model.objects.filter(
                cnpj_fundo__in=self.cnpj_fundos,
                data=Subquery(subquery)
            ).values()

            if model._meta.db_table == 'cotas_fundos':
                self.create_cnpj_fundo_last_date_map(data)

        else:
            data = model.objects.filter(cnpj_fundo=self.cnpj, data=self.date).values()

        return data
    
    def check_null_dataframe(self, df: pd.DataFrame):

        if df.empty:
            carteiras = GetCarteiraNome().transform_cnpj_to_carteira(self.cnpj)
            df = pd.DataFrame({'carteira': carteiras[self.cnpj], 'valor': [0] * len(carteiras[self.cnpj])})
            return df
        else:
            return df

    def calculate_pl(self):

        if self.cnpj is None:
            try:
                data = self.get_data(CotasFundo)
                cotas = pd.DataFrame.from_records(data)
                cotas_grouped = cotas.groupby('cnpj_fundo')['pl'].sum().reset_index()
                cotas_grouped.columns = ['CNPJ Fundo', 'Patrimônio Líquido (PL)']
            except:
                cotas_grouped = pd.DataFrame({'CNPJ Fundo': self.cnpj_fundos, 'Patrimônio Líqudio (PL)': [0] * len(self.cnpj_fundos)})
        else:
            try:
                data = self.get_data(CotasFundo)
                cotas = pd.DataFrame.from_records(data)
                cotas_grouped = cotas.groupby('carteira')['pl'].sum().reset_index()
                cotas_grouped['Subordinação'] = cotas_grouped['pl']/cotas_grouped['pl'].sum()
                cotas_grouped['Subordinação'] = cotas_grouped['Subordinação'].apply(lambda x: f'{round(x*100, 2)}%')
                cotas_grouped.columns = ['Nome Carteira', 'Patrimônio Líquido (PL)', 'Subordinação']
            except:
                carteiras = CotasFundo.objects.filter(cnpj_fundo=self.cnpj).values_list('carteira', flat=True).distinct() 
                cotas_grouped = pd.DataFrame({'Nome Carteira': carteiras, 'Patrimônio Líquido (PL)': [0] * len(carteiras), 'Subordinação': [0] * len(carteiras)})

        return cotas_grouped
    
    def calculate_available(self):

        if self.cnpj is None:
            try:
                disponivel = self.get_data(Disponibilidade)
                disponivel_df = pd.DataFrame.from_records(disponivel)
                disponivel_grouped = disponivel_df.groupby('cnpj_fundo')['saldo'].sum().reset_index()
                disponivel_grouped.columns = ['CNPJ Fundo', 'Disponível']
            except:
                disponivel_grouped = pd.DataFrame({'CNPJ Fundo': self.cnpj_fundos, 'Disponível': [0] * len(self.cnpj_fundos)})
        else:
            try:
                disponivel = self.get_data(Disponibilidade)
                disponivel_df = pd.DataFrame.from_records(disponivel)
                disponivel_grouped = disponivel_df.groupby('carteira')['saldo'].sum().reset_index()
                disponivel_grouped.columns = ['Nome Carteira', 'Disponível']
            except:
                carteiras = CotasFundo.objects.filter(cnpj_fundo=self.cnpj).values_list('carteira', flat=True).distinct() 
                disponivel_grouped = pd.DataFrame({'Nome Carteira': carteiras, 'Disponível': [0] * len(carteiras)})

        return disponivel_grouped

    def calculate_receivables(self):

        if self.cnpj is None:
            try:
                recebiveis = self.get_data(Receber)
                recebiveis_df = pd.DataFrame.from_records(recebiveis)
                recebiveis_grouped = recebiveis_df[recebiveis_df['detalhes'].str.strip() == 'Direito Creditório'].groupby('cnpj_fundo')['valor'].sum().reset_index()
                recebiveis_ativos = recebiveis_df[~recebiveis_df['detalhes'].isin(['Outros', 'Direito Creditório'])].groupby('cnpj_fundo')['valor'].sum().reset_index()
                recebiveis_total = pd.merge(left=recebiveis_grouped, right=recebiveis_ativos, on='cnpj_fundo', how='outer')
                recebiveis_total.columns = ['CNPJ Fundo', 'Direitos Creditórios', 'Ativos a Receber']
            except:
                recebiveis_total = pd.DataFrame({'CNPJ Fundo': self.cnpj_fundos, 'Recebíveis': [0] * len(self.cnpj_fundos), 'Ativos a Receber': [0] * len(self.cnpj_fundos)})
        else:   
            try: 
                recebiveis = self.get_data(Receber)
                recebiveis_df = pd.DataFrame.from_records(recebiveis)
                recebiveis_grouped = recebiveis_df[recebiveis_df['detalhes'].str.strip() == 'Direito Creditório'].groupby('carteira')['valor'].sum().reset_index()
                recebiveis_grouped = self.check_null_dataframe(recebiveis_grouped)
                recebiveis_ativos = recebiveis_df[~recebiveis_df['detalhes'].isin(['Outros', 'Direito Creditório'])].groupby('carteira')['valor'].sum().reset_index()
                recebiveis_ativos = self.check_null_dataframe(recebiveis_ativos)
                recebiveis_total = pd.merge(left=recebiveis_grouped, right=recebiveis_ativos, on='carteira', how='outer')
                recebiveis_total.columns = ['Nome Carteira', 'Direitos Creditórios', 'Ativos a Receber']
            except:
                carteiras = CotasFundo.objects.filter(cnpj_fundo=self.cnpj).values_list('carteira', flat=True).distinct() 
                recebiveis_total = pd.DataFrame({'Nome Carteira': carteiras, 'Ativos a Receber': [0] * len(carteiras), 'Direitos Creditórios': [0] * len(carteiras)})

        return recebiveis_total

    def calculate_payables(self):

        if self.cnpj is None:
            try:
                pagar = self.get_data(Pagar)
                pagar_df = pd.DataFrame.from_records(pagar)
                custos_pagar = pagar_df[pagar_df['detalhes'].str.strip() != 'Outros'].groupby('cnpj_fundo')['valor'].sum().reset_index()
                valid = pagar_df[pagar_df['despesa'].str.strip() == 'VALID'].groupby('cnpj_fundo')['valor'].sum().reset_index()
                pdd = pagar_df[(pagar_df['despesa'].str.contains('PDD')) | (pagar_df['despesa'].str.contains('pdd'))].groupby('cnpj_fundo')['valor'].sum().reset_index()
                pagar_total = pd.merge(left=custos_pagar, right=valid, on='cnpj_fundo', how='outer')
                pagar_total = pd.merge(left=pagar_total, right=pdd, on='cnpj_fundo', how='outer')
                pagar_total.columns = ['CNPJ Fundo', 'Custos a Pagar', 'VALID', 'PDD']
            except:
                pagar_total = pd.DataFrame({'CNPJ Fundo': self.cnpj_fundos, 'Custos a Pagar': [0] * len(self.cnpj_fundos), 'VALID': [0] * len(self.cnpj_fundos), 'PDD': [0] * len(self.cnpj_fundos)}) 
                
        else:
            try:
                pagar = self.get_data(Pagar)
                pagar_df = pd.DataFrame.from_records(pagar)
                custos_pagar = pagar_df[pagar_df['detalhes'].str.strip() != 'Outros'].groupby('carteira')['valor'].sum().reset_index()
                custos_pagar = self.check_null_dataframe(custos_pagar)
                valid = pagar_df[pagar_df['despesa'].str.strip() == 'VALID'].groupby('carteira')['valor'].sum().reset_index()
                valid = self.check_null_dataframe(valid)
                pdd = pagar_df[pagar_df['despesa'].str.contains('PDD')].groupby('carteira')['valor'].sum().reset_index()
                pdd = self.check_null_dataframe(pdd)
                pagar_total = pd.merge(left=custos_pagar, right=valid, on='carteira', how='outer')
                pagar_total = pd.merge(left=pagar_total, right=pdd, on='carteira', how='outer')
                pagar_total.columns = ['Nome Carteira', 'Custos a Pagar', 'VALID', 'PDD']
            except:
                carteiras = CotasFundo.objects.filter(cnpj_fundo=self.cnpj).values_list('carteira', flat=True).distinct() 
                pagar_total = pd.DataFrame({'Nome Carteira': carteiras, 'Custos a Pagar': [0] * len(carteiras), 'VALID': [0] * len(carteiras), 'PDD': [0] * len(carteiras)})

        return pagar_total
    
    def calculate_compromissada(self):

        if self.cnpj is None:
            try:
                compromissada = self.get_data(Compromissada)
                compromissada_df = pd.DataFrame.from_records(compromissada)
                compromissada_grouped = compromissada_df.groupby('cnpj_fundo')['mercado_atual'].sum().reset_index()
                compromissada_grouped.columns = ['CNPJ Fundo', 'Compromissada']
                return compromissada_grouped
            except:
                compromissada_grouped = pd.DataFrame({'CNPJ Fundo': self.cnpj_fundos, 'Compromissada': [0] * len(self.cnpj_fundos)})
                return compromissada_grouped
        
        else:
            try:
                compromissada = self.get_data(Compromissada)
                compromissada_df = pd.DataFrame.from_records(compromissada)
                compromissada_grouped = compromissada_df.groupby('carteira')['mercado_atual'].sum().reset_index()
                compromissada_grouped.columns = ['Nome Carteira', 'Compromissada']
                return compromissada_grouped  
            except:
                carteiras = CotasFundo.objects.filter(cnpj_fundo=self.cnpj).values_list('carteira', flat=True).distinct()
                compromissada_grouped = pd.DataFrame({'Nome Carteira': carteiras, 'Compromissada': [0] * len(carteiras)})
                return compromissada_grouped
    
    def create_table(self):

        cotas, disponivel, recebiveis_total, pagar_total, compromissada = self.calculate_pl(), self.calculate_available(), self.calculate_receivables(), self.calculate_payables(), self.calculate_compromissada()
        
        if self.cnpj is None:
            final_df = cotas.merge(disponivel, on='CNPJ Fundo', how='outer').merge(recebiveis_total, on='CNPJ Fundo', how='outer').merge(pagar_total, on='CNPJ Fundo', how='outer').merge(compromissada, on='CNPJ Fundo', how='outer')
            final_df['Data'] = final_df['CNPJ Fundo'].map(self.cnpj_fundo_last_date_map)
            nome_fundo_dict = GetCarteiraNome().transform_cnpj_to_nome()
            final_df['Fundo'] = final_df['CNPJ Fundo'].map(nome_fundo_dict)
            final_df = final_df[['Fundo', 'Data', 'Patrimônio Líquido (PL)', 'Disponível', 'Compromissada', 'Direitos Creditórios', 'PDD', 'Ativos a Receber', 'Custos a Pagar', 'VALID']]
            
        else:
            final_df = cotas.merge(disponivel, on='Nome Carteira', how='outer').merge(recebiveis_total, on='Nome Carteira', how='outer').merge(pagar_total, on='Nome Carteira', how='outer').merge(compromissada, on='Nome Carteira', how='outer')
            nome_carteira_dict = GetCarteiraNome().transform_carteira_to_nome()
            final_df['Nome Carteira'] = final_df['Nome Carteira'].map(nome_carteira_dict)
            final_df['Data'] = self.date
            final_df = final_df[['Nome Carteira', 'Data', 'Patrimônio Líquido (PL)', 'Subordinação', 'Disponível', 'Compromissada', 'Direitos Creditórios', 'PDD', 'Ativos a Receber', 'Custos a Pagar', 'VALID']]

        final_df.fillna(0, inplace=True)

        for col in ['Patrimônio Líquido (PL)', 'Disponível', 'Compromissada', 'Direitos Creditórios', 'PDD', 'Ativos a Receber', 'Custos a Pagar', 'VALID']:
            final_df[col] = final_df[col].astype(float)

        final_df['PDD'] = final_df['PDD'].apply(lambda x: -x if x > 0 else x)
        final_df['Custos a Pagar'] = final_df['Custos a Pagar'].apply(lambda x: -x if x > 0 else x)
        final_df['VALID'] = final_df['VALID'].apply(lambda x: -x if x > 0 else x)
        final_df['Ativos a Receber'] = final_df['Ativos a Receber'].apply(lambda x: -x if x < 0 else x)
        return final_df

class FundsAggreggatedMetrics:
    
    def __init__(self):
        pass
    
    def calculate_aggreggated_metrics(self, metric_table):
 
        total_pl = metric_table['Patrimônio Líquido (PL)'].sum()
        return total_pl
    
    def calculate_active_assets(self, date, cnpj):
        
        max_data_disponibilidade = Disponibilidade.objects.filter(cnpj_fundo=cnpj).aggregate(last_date=Max('data'))['last_date'].strftime("%Y-%m-%d")
        max_data_compromissada = Compromissada.objects.filter(cnpj_fundo=cnpj).aggregate(last_date=Max('data'))['last_date'].strftime("%Y-%m-%d")
        
        date = min(max_data_disponibilidade, max_data_compromissada) if date.strftime('%Y-%m-%d') > max_data_disponibilidade or date.strftime('%Y-%m-%d') > max_data_compromissada else date
        
        disponibilidade_agg = Disponibilidade.objects.filter(
            data=date,
            cnpj_fundo=cnpj    
        ).values('data', 'cnpj_fundo').annotate(
            saldo=Sum('saldo')
        )

        # Aggregate mercado_atual from Compromissada
        compromissada_agg = Compromissada.objects.filter(
            data=date,
            cnpj_fundo=cnpj    
        ).values('data', 'cnpj_fundo').annotate(
            mercado_atual=Sum('mercado_atual')
        )

        # Convert querysets to DataFrames
        df_disponibilidade = pd.DataFrame(list(disponibilidade_agg))
        df_compromissada = pd.DataFrame(list(compromissada_agg))

        # Merge DataFrames on 'data' and 'cnpj_fundo'
        merged_df = pd.merge(df_disponibilidade, df_compromissada, on=['data', 'cnpj_fundo'], how='left')

        # Fill NaN values with 0 (assuming financial data)
        merged_df.fillna(0, inplace=True)

        # Optionally summing up 'saldo' and 'mercado_atual' into a new column 'd'
        merged_df['d'] = merged_df['saldo'] + merged_df['mercado_atual']
        return merged_df['d'].values[0]
    
    def calculate_credit_right(self, date, cnpj):
        
        max_data_receber = Receber.objects.filter(cnpj_fundo=cnpj, detalhes='Direito Creditório').aggregate(last_date=Max('data'))['last_date'].strftime("%Y-%m-%d")
        print(max_data_receber)
        
        
        date = max_data_receber if date.strftime("%Y-%m-%d") > max_data_receber else date
        print(date)
        
        results = Receber.objects.filter(
            detalhes='Direito Creditório',
            data=date,
            cnpj_fundo=cnpj
        ).values(
            'data', 'cnpj_fundo'
        ).annotate(
            total_valor=Sum('valor')
        ).order_by('data', 'cnpj_fundo')
        
        return [item['total_valor'] for item in results][0]
    
    def calculate_provisions(self, date, cnpj):
        
        max_data_pagar = Pagar.objects.filter(cnpj_fundo=cnpj).aggregate(last_date=Max('data'))['last_date'].strftime("%Y-%m-%d")
        
        date = max_data_pagar if date.strftime("%Y-%m-%d") > max_data_pagar else date
        
        pagar_results = Pagar.objects.filter(
            cnpj_fundo=cnpj,
            data=date
        ).values(
            'data', 'cnpj_fundo'  # Grouping by these fields
        ).annotate(
            total_valor=Sum('valor')  # Summing 'valor' for each group
        ).order_by('data', 'cnpj_fundo')  # Ordering results by 'data' and 'cnpj_fundo'
        
        return [item['total_valor'] for item in pagar_results][0]

# class FundsOverviewMetrics:
    
#     def __init__(self, cnpj_fundos=None, cnpj=None, date=None):
#         self.cnpj_fundos = cnpj_fundos
#         self.cnpj = cnpj
#         self.date = date
    
#     def get_dataframe(self, model: Type[Model], group_by_field, agg_field, column_names, filter_field=None, filter_value=None):
#         try:
#             data = self.get_data(model, filter_field, filter_value)
#             df = pd.DataFrame.from_records(data)
#             grouped_df = df.groupby(group_by_field)[agg_field].sum().reset_index()
#             grouped_df.columns = column_names
#         except Exception as e:
#             print(f"An exception occurred: {e}")
#             grouped_df = pd.DataFrame({column_names[0]: self.cnpj_fundos, column_names[1]: [0] * len(self.cnpj_fundos)})

#         return grouped_df

#     def get_data(self, model: Type[Model], filter_field=None, filter_value=None):
#         filters = {'cnpj_fundo__in': self.cnpj_fundos} if self.cnpj is None else {'cnpj_fundo': self.cnpj, 'data': self.date}

#         if filter_field and filter_value:
#             filters[filter_field] = filter_value

#         subquery = CotasFundo.objects.filter(cnpj_fundo=OuterRef('cnpj_fundo')).order_by('-data').values('data')[:1]
#         data = model.objects.filter(**filters, data=Subquery(subquery)).values()

#         return data

#     def create_table(self):
#         cotas = self.get_dataframe(CotasFundo, 'cnpj_fundo', 'pl', ['CNPJ Fundo', 'Patrimônio Líquido (PL)'])
#         available = self.get_dataframe(Disponibilidade, 'cnpj_fundo', 'saldo', ['CNPJ Fundo', 'Disponível'])
#         receivables = self.get_dataframe(Receber, 'cnpj_fundo', 'valor', ['CNPJ Fundo', 'Recebíveis'], 'detalhes', 'Direito Creditório')
#         payables = self.get_dataframe(Pagar, 'cnpj_fundo', 'valor', ['CNPJ Fundo', 'Custos a Pagar'])
#         compromissada = self.get_dataframe(Compromissada, 'cnpj_fundo', 'mercado_atual', ['CNPJ Fundo', 'Compromissada'])

#         final_df = cotas.merge(available, on='CNPJ Fundo', how='outer').merge(receivables, on='CNPJ Fundo', how='outer').merge(payables, on='CNPJ Fundo', how='outer').merge(compromissada, on='CNPJ Fundo', how='outer')

#         return final_df