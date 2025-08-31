import os
import pandas as pd
from django.core.management.base import BaseCommand
from dashboard.models import Feriado 



class Command(BaseCommand):
    help = 'Importa feriados do CSV'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', type=str, help='Caminho do arquivo CSV')

    def handle(self, *args, **kwargs):
        csv_path = kwargs['csv_path']

        if not os.path.exists(csv_path):
            self.stderr.write(self.style.ERROR(f"Arquivo não encontrado: {csv_path}"))
            return

        try:
            df = pd.read_csv(csv_path, parse_dates=['Data'], encoding='utf-8-sig')
        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Erro ao ler o CSV: {e}"))
            return

        if not {'Data', 'Feriado', 'Dia da Semana'}.issubset(df.columns):
            self.stderr.write(self.style.ERROR("O CSV precisa conter as colunas: Data, Feriado, Dia da Semana"))
            return

        df['Data'] = pd.to_datetime(df['Data']).dt.date

        total_importados = 0
        for _, row in df.iterrows():
            try:
                feriado, created = Feriado.objects.get_or_create(
                    data=row['Data'],
                    defaults={
                        'descricao': row['Feriado'],
                        'tipo': row['Dia da Semana']
                    }
                )
                if created:
                    total_importados += 1
            except Exception as e:
                self.stderr.write(self.style.WARNING(f"Erro ao importar {row['Data']}: {e}"))

        self.stdout.write(self.style.SUCCESS(f'{total_importados} feriados importados.'))
