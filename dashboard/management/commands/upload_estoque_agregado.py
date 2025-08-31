from dashboard.models import EstoqueManual, EstoqueFundoAgregagado
from django.db import connection
from decimal import Decimal
from django.core.management.base import BaseCommand
from datetime import datetime
import pandas as pd

def generate_query_estoque(start_date):
    query_estoque = f"""
        WITH liquidacao_tb AS (
            SELECT campo_chave, SUM(valor_nominal_baixa) AS valor_nominal_baixa
            FROM public.liquidacao_manual
            WHERE 1=1 
            AND DATE(data_baixa_custod) < '{start_date}'::date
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
                a.sacado_cnpj_cpf,
                a.sacado_nome,
                a.id_titulo,
                a.numero_titulo,
                COALESCE(l.valor_nominal_baixa, 0) AS valor_nominal_baixa
            FROM public.aquisicao_manual a
            LEFT JOIN liquidacao_tb l USING (campo_chave)
            WHERE 1=1 
            AND a.data_aquisicao < '{start_date}'::date
        ),
        valor_presente_tb AS (
            SELECT DISTINCT 
                t.data_aquisicao,
                t.cnpj_fundo,
                t.sacado_cnpj_cpf,
                t.data_vencimento,
                t.sacado_nome,
                t.id_titulo,
                t.valor_nominal_original,
                t.numero_titulo,
                t.campo_chave,
                (t.valor_nominal_original - t.valor_nominal_baixa) AS valor_nominal_atual,
                ((t.valor_nominal_original - t.valor_nominal_baixa) / 
                ((t.valor_nominal_original / t.valor_aquisicao) ^ 
                ((du1.dias_uteis)::float / NULLIF((du2.dias_uteis)::float, 0)))
                ) AS valor_presente,
                '{start_date}'::date AS data_estoque
            FROM aquisicao_liquidacao_tb t
            LEFT JOIN public.dias_uteis du1
            ON du1.data_inicio = LEAST('{start_date}'::date, t.data_vencimento)
            AND du1.data_fim    = GREATEST('{start_date}'::date, t.data_vencimento)
            LEFT JOIN public.dias_uteis du2
            ON du2.data_inicio = LEAST(t.data_aquisicao, t.data_vencimento)
            AND du2.data_fim    = GREATEST(t.data_aquisicao, t.data_vencimento)
            AND (t.valor_nominal_original - t.valor_nominal_baixa) > 0
            WHERE (du2.dias_uteis) > 0
            ORDER BY t.data_aquisicao ASC
        ),
        faixas_tb AS (
            SELECT 
                floor::BIGINT AS floor,
                cap::BIGINT AS cap,
                faixa::DOUBLE PRECISION AS faixa
            FROM (
                VALUES
                    (0,   5,     0.0),
                    (6,   15,    0.005),
                    (16,  30,    0.025),
                    (31,  60,    0.05),
                    (61,  90,    0.1),
                    (91,  120,   0.25),
                    (121, 150,   0.5),
                    (151, 180,   0.75),
                    (181, 999999, 1.0)
            ) AS faixa_table(floor, cap, faixa)
        ),
        vencimento_minimo_nao_classificado AS (
            SELECT 
                sacado_cnpj_cpf,
                MIN(data_vencimento) AS data_menor_vencimento
            FROM valor_presente_tb
            GROUP BY 1
        ),
        nao_classificado_com_pdd AS (
            SELECT 
                *,
                data_estoque - data_menor_vencimento AS dias_diferenca,
                faixa AS pdd_percentual,
                ROUND((CAST(faixa AS numeric) * CAST(valor_presente AS numeric)), 2) AS pdd_calculado_valor
            FROM valor_presente_tb
            LEFT JOIN vencimento_minimo_nao_classificado USING (sacado_cnpj_cpf)
            LEFT JOIN faixas_tb ON data_estoque - data_menor_vencimento BETWEEN floor AND cap
        )
        SELECT 
            cnpj_fundo,
            nome_abreviado,
            data_estoque,
            SUM(valor_nominal_atual) AS valor_nominal_atual,            
            SUM(valor_presente) AS valor_presente,
            SUM(CASE WHEN data_vencimento < data_estoque THEN valor_nominal_atual END) AS valor_em_atraso,
            SUM(pdd_calculado_valor) AS valor_pdd,
            COUNT(DISTINCT campo_chave) AS contratos_totais
        FROM nao_classificado_com_pdd 
        LEFT JOIN fundos USING (cnpj_fundo)
        GROUP BY 1, 2, 3
        """
        
    return query_estoque


class Command(BaseCommand):
    
    def __init__(self):
        super().__init__()
        
    def handle(self, *args, **kwargs):
        
        today = datetime.now().strftime('%Y-%m-%d')
    
        for date in pd.date_range('2025-07-27', today, freq='1D'):
            query_estoque = generate_query_estoque(date)
    
            with connection.cursor() as cursor:
                print('Executing query to fetch estoque data...')
                cursor.execute(query_estoque)
                print('Query executed successfully, fetching results...')
                
                # Extract column names
                columns = [col[0] for col in cursor.description]
                results = cursor.fetchall()
                
                # Create DataFrame for readability/debug
                df = pd.DataFrame(results, columns=columns)
                print(df)

                # Insere os dados no modelo EstoqueFundoAgregagado
                for row in results:
                    row_dict = dict(zip(columns, row))

                    EstoqueFundoAgregagado.objects.create(
                        cnpj_fundo=row_dict['cnpj_fundo'],
                        data_estoque=row_dict['data_estoque'],
                        valor_nominal_atual=Decimal(row_dict['valor_nominal_atual']),
                        valor_presente=Decimal(row_dict['valor_presente']),
                        valor_em_atraso=Decimal(row_dict['valor_em_atraso']) if row_dict['valor_em_atraso'] is not None else Decimal('0'),
                        pdd=Decimal(row_dict['valor_pdd']) if row_dict['valor_pdd'] is not None else Decimal('0'),
                        quantidade_contratos=int(row_dict['contratos_totais']),
                    )
                
                print(f"{len(results)} registros inseridos com sucesso para a data {date}.")
            
            



        # WITH liquidacao_tb AS (
        #     SELECT campo_chave, SUM(valor_nominal_baixa) AS valor_nominal_baixa
        #     FROM public.liquidacao_manual
        #     WHERE 1=1 
        #     AND DATE(data_baixa_custod) < '2025-06-18'::date
        #     GROUP BY campo_chave
        # ),
        # aquisicao_liquidacao_tb AS (
        #     SELECT 
        #         a.cnpj_fundo,
        #         a.campo_chave,
        #         a.data_aquisicao,
        #         a.data_vencimento,
        #         a.valor_nominal_original,
        #         a.valor_aquisicao,
        #         a.sacado_cnpj_cpf,
        #         a.sacado_nome,
        #         a.id_titulo,
        #         a.numero_titulo,
        #         COALESCE(l.valor_nominal_baixa, 0) AS valor_nominal_baixa
        #     FROM public.aquisicao_manual a
        #     LEFT JOIN liquidacao_tb l USING (campo_chave)
        #     WHERE 1=1 
        #     AND a.data_aquisicao < '2025-06-18'::date
        # ),
        # final_tb AS (
        #     SELECT DISTINCT 
        #         t.data_aquisicao,
        #         t.cnpj_fundo,
        #         t.sacado_cnpj_cpf,
        #         t.sacado_nome,
        #         t.id_titulo,
        #         t.data_vencimento,
        #         t.valor_nominal_original,
        #         t.numero_titulo,
        #         t.campo_chave,
        #         (t.valor_nominal_original - t.valor_nominal_baixa) AS valor_nominal_atual,
        #         ((t.valor_nominal_original - t.valor_nominal_baixa) / 
        #         ((t.valor_nominal_original / t.valor_aquisicao) ^ 
        #         ((du1.dias_uteis)::float / NULLIF((du2.dias_uteis)::float, 0)))
        #         ) AS valor_presente,
        #         '2025-06-18'::date AS data_estoque
        #     FROM aquisicao_liquidacao_tb t
        #     LEFT JOIN public.dias_uteis du1
        #     ON du1.data_inicio = LEAST('2025-06-18'::date, t.data_vencimento)
        #     AND du1.data_fim    = GREATEST('2025-06-18'::date, t.data_vencimento)
        #     LEFT JOIN public.dias_uteis du2
        #     ON du2.data_inicio = LEAST(t.data_aquisicao, t.data_vencimento)
        #     AND du2.data_fim    = GREATEST(t.data_aquisicao, t.data_vencimento)
        #     AND (t.valor_nominal_original - t.valor_nominal_baixa) > 0
        #     WHERE (du2.dias_uteis) > 0
        #     ORDER BY t.data_aquisicao ASC
        # )
        # SELECT 
        #     cnpj_fundo,
        #     nome_abreviado,
        #     data_estoque,
        #     SUM(valor_nominal_atual) AS valor_nominal_atual,            
        #     SUM(valor_presente) AS valor_presente,
        #     SUM(CASE WHEN data_vencimento < data_estoque THEN valor_nominal_atual END) AS valor_em_atraso
        # FROM final_tb 
        # LEFT JOIN fundos USING (cnpj_fundo)
        # GROUP BY 1, 2, 3