import os
import pandas as pd
from datetime import datetime
from django.core.management.base import BaseCommand
from dashboard.models import Feriado, AquisicaoManual

class Command(BaseCommand):
    
    def handle(self, *args, **kwargs):
        
        columns_mapping = {
            'CNPJ_FUNDO': 'cnpj_fundo', 
            "SacadoCnpjCpf": "sacado_cnpj_cpf",
            "SacadoNome": "sacado_nome",
            "IdTituloVx": "id_titulo",
            "DataAquisicao": "data_aquisicao",
            "DataVencimento": "data_vencimento",
            "NumeroTitulo": "numero_titulo",
            "CampoChave": "campo_chave",
            "ValorAquisicao": "valor_aquisicao",
            "ValorNominalAtual": "valor_nominal_original"
        }    
        
        # cnpj_fundo = '47.117.773/0001-16'
        chunk_size = 10000
        
        csvs_paths = [
            'inss_to_upload (3).csv'  
        ]
        
        for csv_path in csvs_paths:
            print(f'\n--- Iniciando leitura de: {csv_path} ---')
            data_upload = datetime.today()

            chunk_iter = pd.read_csv(csv_path, sep=';', chunksize=chunk_size)

            total_importados = 0
            chunk_num = 1
            for chunk in chunk_iter:
                print(f'\nProcessando chunk {chunk_num}...')
                print(f'Columns are: {chunk.columns}')
                chunk = chunk.rename(columns_mapping, axis=1)
                chunk = chunk[columns_mapping.values()]

                chunk['data_aquisicao'] = pd.to_datetime(chunk['data_aquisicao'], format='%d/%m/%Y').dt.strftime('%Y-%m-%d')
                chunk['data_vencimento'] = pd.to_datetime(chunk['data_vencimento'], format='%d/%m/%Y').dt.strftime('%Y-%m-%d')
                chunk['valor_aquisicao'] = chunk['valor_aquisicao'].str.replace('.', '', regex=False).str.replace(',', '.', regex=False).astype(float)
                chunk['valor_nominal_original'] = chunk['valor_nominal_original'].str.replace('.', '', regex=False).str.replace(',', '.', regex=False).astype(float)

                print('Filtrando duplicados já existentes no banco...')
                
                existing_keys = set(
                    AquisicaoManual.objects
                    .filter(campo_chave__in=chunk['campo_chave'].unique())
                    .values_list('campo_chave', flat=True)
                )
                
                print(f'Existem {len(existing_keys)} já carregadas.')
                

                chunk = chunk[~chunk['campo_chave'].isin(existing_keys)]
                    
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
                
                aquisicoes = [
                    AquisicaoManual(
                        cnpj_fundo=row['cnpj_fundo'],
                        sacado_cnpj_cpf=row['sacado_cnpj_cpf'],
                        sacado_nome=row['sacado_nome'],
                        id_titulo=row['id_titulo'],
                        data_aquisicao=row['data_aquisicao'],
                        data_vencimento=row['data_vencimento'],
                        numero_titulo=row['numero_titulo'],
                        campo_chave=row['campo_chave'],
                        valor_aquisicao=row['valor_aquisicao'],
                        valor_nominal_original=row['valor_nominal_original'],
                        data_upload=data_upload
                    )
                    for _, row in chunk.iterrows()
                ]

                if aquisicoes:
                    AquisicaoManual.objects.bulk_create(aquisicoes, batch_size=10000)
                    total_importados += len(aquisicoes)
                    print(f'{len(aquisicoes)} registros importados nesse chunk.')

                chunk_num += 1

                self.stdout.write(self.style.SUCCESS(f'{total_importados} aquisições importadas do arquivo {csv_path}.'))
            
            self.stdout.write(self.style.SUCCESS(f'{total_importados} aquisições importadas do arquivo {csv_path}.'))