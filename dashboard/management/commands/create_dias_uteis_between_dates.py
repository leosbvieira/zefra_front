from dashboard.models import DiasUteis
from django.db import connection
from decimal import Decimal
from django.core.management.base import BaseCommand


BATCH_SIZE = 10000

# QUERY = """
# WITH calendario AS (
#     SELECT 
#         d::date AS data,
#         CASE 
#             WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN 'Y'
#             WHEN f.data IS NOT NULL THEN 'Y'
#             ELSE 'N'
#         END AS is_holiday
#     FROM generate_series(DATE '2025-06-02', DATE '2025-06-30', INTERVAL '1 day') d
#     LEFT JOIN feriado f ON f.data = d
# ),
# business_day_pairs AS (
#     SELECT
#         d1.data AS data_inicio,
#         d2.data AS data_fim,
#         COUNT(*) AS dias_uteis
#     FROM calendario d1
#     JOIN calendario d2 ON d2.data >= d1.data
#     JOIN calendario d3 ON d3.data BETWEEN d1.data AND d2.data
#     WHERE d3.is_holiday = 'N'
#     GROUP BY d1.data, d2.data
# ),
# business_day_pairs_new AS (
#     SELECT 
#         bdp.data_inicio,
#         bdp.data_fim,
#         bdp.dias_uteis
#     FROM business_day_pairs bdp
#     LEFT JOIN public.dias_uteis du
#       ON bdp.data_inicio = du.data_inicio
#      AND bdp.data_fim = du.data_fim
#     WHERE du.data_inicio IS NULL
# )
# SELECT 
#     data_inicio,
#     data_fim,
#     dias_uteis
# FROM business_day_pairs_new
# ORDER BY data_inicio, data_fim;
# """

QUERY = """
WITH calendario AS (
    SELECT 
        d::date AS data,
        CASE 
            WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN 'Y' 
            WHEN f.data IS NOT NULL THEN 'Y'               
            ELSE 'N'
        END AS is_holiday
    FROM generate_series(DATE '2025-10-06', DATE '2037-12-31', INTERVAL '1 day') d
    LEFT JOIN feriado f ON f.data = d
),
business_day_pairs AS (
    SELECT
        d1.data AS data_inicio,
        d2.data AS data_fim,
        COUNT(*) FILTER (WHERE d3.is_holiday = 'N') AS dias_uteis
    FROM calendario d1
    JOIN calendario d2 ON d2.data >= d1.data
    JOIN calendario d3 ON d3.data BETWEEN d1.data AND d2.data
    GROUP BY d1.data, d2.data
)
SELECT 
    bdp.data_inicio,
    bdp.data_fim,
    bdp.dias_uteis
FROM business_day_pairs bdp
LEFT JOIN dias_uteis du
  ON du.data_inicio = bdp.data_inicio AND du.data_fim = bdp.data_fim
WHERE du.data_inicio IS NULL
ORDER BY bdp.data_inicio, bdp.data_fim;
"""

class Command(BaseCommand):
    help = 'Carrega tabela DiasUteis com base em calendário acumulado'

    def handle(self, *args, **kwargs):
        self.stdout.write("Executando query...")
        with connection.cursor() as cursor:
            cursor.execute(QUERY)
            columns = [col[0] for col in cursor.description]

            print(columns)

            objs = []
            total_registros = 0
            LOG_INTERVAL = 100
            
            for i, row in enumerate(cursor.fetchall(), 1):
                
                data = dict(zip(columns, row))
                obj = DiasUteis(
                    data_inicio=data['data_inicio'],
                    data_fim=data['data_fim'],
                    dias_uteis=data['dias_uteis']
                )
                objs.append(obj)
                
                if i % LOG_INTERVAL == 0:
                    self.stdout.write(f"[{i}] Exemplo: {data}")

                if len(objs) >= BATCH_SIZE:
                    DiasUteis.objects.bulk_create(objs, ignore_conflicts=True)
                    objs.clear()
                    self.stdout.write(f'{i} registros processados...')

            if objs:
                DiasUteis.objects.bulk_create(objs, ignore_conflicts=True)
                self.stdout.write(f'Total final: {i} registros carregados.')

        self.stdout.write("Carga completa.")