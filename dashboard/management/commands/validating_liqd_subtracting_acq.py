from dashboard.models import EstoqueManual
from django.db import connection
from decimal import Decimal
from django.core.management.base import BaseCommand

campo_chave = "401107981-038-084"
# cnpj_fundo = "47.117.855/0001-60"
data_estoque = "2025-06-18"

query_estoque = f"""
WITH liquidacao_tb AS (
    SELECT campo_chave, SUM(valor_nominal_baixa) AS valor_nominal_baixa
    FROM public.liquidacao_manual
    WHERE campo_chave = '{campo_chave}'
    GROUP BY campo_chave
),
aquisicao_liquidacao_tb AS (
    SELECT 
        a.cnpj_fundo,
        a.campo_chave,
        a.data_aquisicao,
        a.data_vencimento,
        a.valor_nominal_original,
        a.valor_aquisicao,
        COALESCE(l.valor_nominal_baixa, 0) AS valor_nominal_baixa
    FROM public.aquisicao_manual a
    INNER JOIN liquidacao_tb l USING (campo_chave)
    WHERE 1=1
      AND a.data_aquisicao <= '{data_estoque}'::date
),
x AS (
SELECT DISTINCT 
    t.cnpj_fundo,
    t.campo_chave,
    '{data_estoque}'::date AS data_estoque,
    t.data_aquisicao,
    t.data_vencimento,
    t.valor_aquisicao,
    t.valor_nominal_original,
    t.valor_nominal_baixa,
    (t.valor_nominal_original - t.valor_nominal_baixa) AS valor_nominal_atual,
    t.valor_nominal_original / t.valor_aquisicao AS value_ratio_today
FROM aquisicao_liquidacao_tb t
)
SELECT *
FROM x
"""

class Command(BaseCommand):
    
    def __init__(self, query_estoque=query_estoque):
        super().__init__()
        self.query_estoque = query_estoque
        
    def handle(self, *args, **kwargs):
        with connection.cursor() as cursor:
            
            print('Executing query to fetch estoque data...')
            print(data_estoque)
            
            i = 1
            
            cursor.execute(self.query_estoque)
            
            print('Query executed successfully, fetching results...')
            
            columns = [col[0] for col in cursor.description]
            results = cursor.fetchall()
            
            print(f'Fetched {len(results)} rows with columns: {columns}')
            
            for row in results:
                
                
                data = dict(zip(columns, row))
                print(i)
                print(data)
                print('-' * 35)
                i += 1
                
                if i == 100:
                    break
                # print(f'Processing row: {data['campo_chave']}, {data['data_estoque']}')

                # obj, created = EstoqueManual.objects.get_or_create(
                #     campo_chave=data['campo_chave'],
                #     data_estoque=data['data_estoque'],
                #     defaults={
                #         'cnpj_fundo': data['cnpj_fundo'],
                #         'data_aquisicao': data['data_aquisicao'],
                #         'data_vencimento': data['data_vencimento'],
                #         'valor_aquisicao': data['valor_aquisicao'],
                #         'valor_nominal_original': data['valor_nominal_original'],
                #         'valor_nominal_baixa': data['valor_nominal_baixa'],
                #         'valor_nominal_atual': data['valor_nominal_atual'],
                #         'value_ratio_today': data['value_ratio_today'],
                #         'prazo_aquisicao': data['prazo_aquisicao'],
                #         'prazo_parcela': data['prazo_parcela'],
                #         'valor_presente': data['valor_presente'],
                #     }
                # )
