import os
import pandas as pd
from datetime import datetime
from django.core.management.base import BaseCommand
from dashboard.models import Feriado, AquisicaoManual, LiquidacaoManual

class Command(BaseCommand):
    
    def handle(self, *args, **kwargs):
        
        columns_mapping = {'CnpjFundo': 'cnpj_fundo',
                            'movimento': 'movimento',
                            'campo_chave': 'campo_chave',
                            'numero_titulo': 'numero_titulo',
                            'id_titulo_custod': 'id_titulo_custodiante',
                            'cpfcnpj_sacado': 'cpfcnpj_sacado',
                            'tipo_baixa': 'tipo_baixa',
                            'valor_nominal_baixa': 'valor_nominal_baixa',
                            'valor_pagamento': 'valor_pagamento',
                            'valor_desconto': 'valor_desconto',
                            'valor_tarifa': 'valor_tarifa',
                            'data_baixa_custod': 'data_baixa_custod',
                            'data_pagamento': 'data_pagamento',
                            'cnpj_fundo': 'cnpj_fundo'}
    
        chunk_size = 10000
        
        csvs_paths = [
            'liq_fundos_ate_06_30_teste.csv'
        ]
        
        for csv_path in csvs_paths:
            print(f'\n--- Iniciando leitura de: {csv_path} ---')
            data_upload = datetime.today()

            chunk_iter = pd.read_csv(csv_path, sep=';', chunksize=chunk_size)

            total_importados = 0
            chunk_num = 1
            for data in chunk_iter:
                print(f'\nProcessando chunk {chunk_num}...')
                
                print(f'Columns are: {data.columns}')
                data = data.rename(columns_mapping, axis=1)
                data = data[columns_mapping.values()]

                for val in ['data_baixa_custod', 'data_pagamento']:
                    if val in data.columns:
                        data[val] = pd.to_datetime(data[val]).dt.strftime('%Y-%m-%d')
                        
                for val in ['valor_pagamento', 'valor_nominal_baixa', 'valor_desconto', 'valor_tarifa']:
                    if val in data.columns:
                        data[val] = data[val].str.replace('$', '').str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False).astype(float)

                print('Filtrando duplicados já existentes no banco...')
                
                # existing_keys = set(
                #     LiquidacaoManual.objects
                #     .filter(campo_chave__in=data['campo_chave'].unique())
                #     .values_list('campo_chave', flat=True)
                # )
                
                # print(f'Existem {len(existing_keys)} já carregadas.')
                
                    
                    # print(idx)
                    # print(row['cnpj_fundo'])
                    
                    # print('cnpj_fundo', len(str(row['cnpj_fundo'])))
                    # print('sacado_cnpj_cpf', len(str(row['sacado_cnpj_cpf'])))
                    # print('sacado_nome', len(str(row['sacado_nome'])))
                    # print('id_titulo', len(str(row['id_titulo'])))
                    # print('data_aquisicao', len(str(row['data_aquisicao'])))
                    # print('data_vencimento', len(str(row['data_vencimento'])))
                    # print('numero_titulo', len(str(row['numero_titulo'])))
                    # print('campo_chave', len(str(row['campo_chave'])))
                    # print('valor_aquisicao', len(str(row['valor_aquisicao'])))
                    # print('valor_nominal_original', len(str(row['valor_nominal_original'])))
                
                liquidacoes = [
                    LiquidacaoManual(
                        cnpj_fundo=row['cnpj_fundo'],
                        movimento=row['movimento'],
                        campo_chave=row['campo_chave'],
                        numero_titulo=row['numero_titulo'],
                        id_titulo_custodiante=row['id_titulo_custodiante'],
                        cpfcnpj_sacado=row['cpfcnpj_sacado'],
                        tipo_baixo=row['tipo_baixa'],
                        valor_nominal_baixa=row['valor_nominal_baixa'],
                        valor_pagamento=row['valor_pagamento'],
                        valor_desconto=row['valor_desconto'],
                        valor_tarifa=row['valor_tarifa'],
                        data_pagamento=row['data_pagamento'],
                        data_baixa_custod=row['data_baixa_custod'],
                        data_upload=data_upload
                    )
                    for _, row in data.iterrows()
                ]

                if liquidacoes:
                    LiquidacaoManual.objects.bulk_create(liquidacoes, batch_size=10000)
                    total_importados += len(liquidacoes)
                    print(f'{len(liquidacoes)} registros importados nesse chunk.')

                chunk_num += 1

                self.stdout.write(self.style.SUCCESS(f'{total_importados} aquisições importadas do arquivo {csv_path}.'))
            
            # self.stdout.write(self.style.SUCCESS(f'{total_importados} aquisições importadas do arquivo {csv_path}.'))