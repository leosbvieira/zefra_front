import os
import pandas as pd
from datetime import datetime
from django.core.management.base import BaseCommand
from dashboard.models import Feriado, ValorAquisicaoNominalUpdate

class Command(BaseCommand):
    
    def handle(self, *args, **kwargs):
        
        chunk_size = 10000
        
        csvs_paths = [
            'update_values_file.csv',
        ]
        
        for csv_path in csvs_paths:
            print(f'\n--- Iniciando leitura de: {csv_path} ---')

            chunk_iter = pd.read_csv(csv_path, sep=',', chunksize=chunk_size)

            total_importados = 0 
            chunk_num = 1
            for chunk in chunk_iter:
                
                chunk['campo_chave'] = chunk['campo_chave'].astype(str)
                
                campo_chave = chunk['campo_chave'].unique()
                if '7002314875076' in campo_chave:
                    print('7002314875076 vai ser uplodado')

                aquisicoes = [
                    ValorAquisicaoNominalUpdate(
                        campo_chave=row['campo_chave'],
                        valor_aquisicao_novo=row['valor_aquisicao'],
                        valor_nominal_original_novo=row['valor_nominal_original']
                    )
                    for _, row in chunk.iterrows()
                ]

                if aquisicoes:
                    ValorAquisicaoNominalUpdate.objects.bulk_create(aquisicoes, batch_size=10000)
                    total_importados += len(aquisicoes)
                    print(f'{len(aquisicoes)} registros importados nesse chunk.')

                chunk_num += 1

                self.stdout.write(self.style.SUCCESS(f'{total_importados} aquisições importadas do arquivo {csv_path}.'))
            
            # self.stdout.write(self.style.SUCCESS(f'{total_importados} aquisições importadas do arquivo {csv_path}.'))