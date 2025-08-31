from dashboard.models import DiasUteis, BusinessDays
from django.db import connection
from decimal import Decimal
from django.core.management.base import BaseCommand

BATCH_SIZE = 10000

QUERY = """
WITH calendar_tb AS (
    SELECT 
        d::date AS data
    FROM generate_series(DATE '2021-04-14', DATE '2040-12-31', INTERVAL '1 day') d
),
holiday_tb AS (
    SELECT
        data,
        'Y' AS is_holiday
    FROM feriado d1
)
SELECT 
    data,
    is_holiday
FROM calendar_tb
LEFT JOIN holiday_tb USING (data)
WHERE is_holiday IS NULL
"""

class Command(BaseCommand):
    help = 'Carrega tabela DiasUteis com base em calendário acumulado'

    def handle(self, *args, **kwargs):
        i = 1
        self.stdout.write("Executando query...")
        with connection.cursor() as cursor:
            cursor.execute(QUERY)
            columns = [col[0] for col in cursor.description]

            print(columns)

            
            objs = []
            for i, row in enumerate(cursor.fetchall(), 1):
                print(row)
                i += 1

                data = dict(zip(columns, row))
                obj = BusinessDays(
                    data=data['data'],
                    tipo='business_days'
                )
                objs.append(obj)

                if len(objs) >= BATCH_SIZE:
                    BusinessDays.objects.bulk_create(objs, ignore_conflicts=True)
                    objs.clear()
                    self.stdout.write(f'{i} registros processados...')

            if objs:
                BusinessDays.objects.bulk_create(objs, ignore_conflicts=True)
                self.stdout.write(f'Total final: {i} registros carregados.')

        self.stdout.write("Carga completa.")