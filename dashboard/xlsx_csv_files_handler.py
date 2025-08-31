import zipfile
import csv
from io import BytesIO, StringIO

from django.http import HttpResponse, StreamingHttpResponse
from django.forms.models import model_to_dict
from openpyxl import Workbook
import pandas as pd
from django.db.models import Q
from openpyxl import Workbook
from django.db import connection

def generate_csv_rows(qs, fieldnames=None):
    yield ','.join(fieldnames or qs.model._meta.get_fields()) + '\n'
    for row in qs.values(*fieldnames):
        yield ','.join(str(row[field]) for field in fieldnames) + '\n'

def generate_excel_worksheet(wb, table, data):
    ws = wb.create_sheet(title=table[:31])
    header_written = False
    for row in data:
        if not header_written:
            ws.append(list(row.keys()))
            header_written = True
        ws.append(list(row.values()))


def create_filename(table_name, nome_fundo, start_date, end_date):
    
    nome_fundo = nome_fundo[:15].upper().replace(' ', '_')
    
    if table_name == 'ArquivoAquisicao':
        return f'Cessoes_{nome_fundo}_{start_date}-{end_date}'
    elif table_name == 'ArquivoLiquidacao':
        return f'Liquidacoes_{nome_fundo}_{start_date}-{end_date}'
    elif table_name == 'ArquivoEstoque':
        return f'Estoque_{nome_fundo}_{start_date}'
    else:
        return None

def download_data_from_table(tables: list, table_date_map: dict, start_date: str, end_date: str, cnpj_fundo: str, nome_fundo: str, file_type='xlsx'):
    if file_type not in ('xlsx', 'csv'):
        return HttpResponse("Invalid file type. Use 'csv' or 'xlsx'.", status=400)

    if file_type == 'xlsx':
        
        wb = Workbook(write_only=True)
        data_found = False

        for table in tables:
            if table in ('ArquivoAquisicao', 'ArquivoLiquidacao'):
                
                model_class, date_field = table_date_map.get(table, (None, None))
                if model_class and date_field:
                    query = Q(**{f'{date_field}__range': [start_date, end_date]}) & Q(cnpj_fundo=cnpj_fundo)
                    qs = model_class.objects.filter(query)
                    if qs.exists():
                        iterator = qs.values().iterator(chunk_size=10000)
                        generate_excel_worksheet(wb, table, iterator)
                        data_found = True
                    else:
                        ws = wb.create_sheet(title=table[:31])
                        ws.append(['Sem Dados'])
                        ws.append([f'Não há dados para a tabela {table} entre as datas {start_date} e {end_date}'])
                        
            elif table == 'ArquivoEstoque':
                print('Generating query estoque...')
                query_estoque = generate_query_estoque(cnpj_fundo, start_date)
                with connection.cursor() as cursor:
                    print('Retrieving estoque data...')
                    cursor.execute(query_estoque)
                    columns = [col[0] for col in cursor.description]
                    results = cursor.fetchall()
                    if results:
                        results_dicts = [dict(zip(columns, row)) for row in results]
                        generate_excel_worksheet(wb, table, results_dicts)
                        data_found = True
                    else:
                        ws = wb.create_sheet(title=table[:31])
                        ws.append(['Sem Dados'])
                        ws.append([query_estoque])
                        
        if not data_found:
            ws = wb.create_sheet(title='No Data')
            ws.append(['Aviso'])
            ws.append(['Sem dados.'])
            
        output = BytesIO()
        wb.save(output)
        output.seek(0)

        filename = create_filename(table, nome_fundo, start_date, end_date)

        response = HttpResponse(output.read(),
                                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename="{filename}.xlsx"'
        return response

    elif file_type == 'csv':
        if len(tables) == 1:
            table = tables[0]
            filename = create_filename(table, nome_fundo, start_date, end_date)

            if table == 'ArquivoEstoque':
                query_estoque = generate_query_estoque(cnpj_fundo, start_date)
                with connection.cursor() as cursor:
                    cursor.execute(query_estoque)
                    columns = [col[0] for col in cursor.description]
                    results = cursor.fetchall()

                    if results:
                        def row_generator():
                            yield ','.join(columns) + '\n'
                            for row in results:
                                yield ','.join(str(col) for col in row) + '\n'

                        response = StreamingHttpResponse(
                            row_generator(),
                            content_type='text/csv'
                        )
                    else:
                        response = HttpResponse(
                            "Aviso\nNão há dados para a tabela entre as datas especificadas.\n",
                            content_type='text/csv'
                        )

                response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'
                return response

            model_class, date_field = table_date_map.get(table, (None, None))
            if not model_class or not date_field:
                return HttpResponse(f"Tabela inválida: {table}", status=400)

            query = Q(**{f'{date_field}__range': [start_date, end_date]}) & Q(cnpj_fundo=cnpj_fundo)
            qs = model_class.objects.filter(query)

            if qs.exists():
                fieldnames = [f.name for f in model_class._meta.fields]
                response = StreamingHttpResponse(
                    generate_csv_rows(qs, fieldnames),
                    content_type='text/csv'
                )
            else:
                response = HttpResponse(
                    "Aviso\nNão há dados para a tabela entre as datas especificadas.\n",
                    content_type='text/csv'
                )

            response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'
            return response

        else:
            # ZIP com múltiplos CSVs
            zip_buffer = BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for table in tables:
                    if table == 'ArquivoEstoque':
                        query_estoque = generate_query_estoque(cnpj_fundo, start_date)
                        with connection.cursor() as cursor:
                            cursor.execute(query_estoque)
                            columns = [col[0] for col in cursor.description]
                            results = cursor.fetchall()

                            if results:
                                csv_content = StringIO()
                                writer = csv.writer(csv_content)
                                writer.writerow(columns)
                                for row in results:
                                    writer.writerow(row)
                                csv_data = csv_content.getvalue()
                            else:
                                csv_data = f"Aviso\nNão há dados para a tabela {table} entre as datas {start_date} e {end_date}\n"

                            zip_file.writestr(f"{table}.csv", csv_data)
                    else:
                        model_class, date_field = table_date_map.get(table, (None, None))
                        if model_class and date_field:
                            query = Q(**{f'{date_field}__range': [start_date, end_date]}) & Q(cnpj_fundo=cnpj_fundo)
                            qs = model_class.objects.filter(query)

                            if qs.exists():
                                fieldnames = [f.name for f in model_class._meta.fields]
                                csv_content = StringIO()
                                writer = csv.DictWriter(csv_content, fieldnames=fieldnames)
                                writer.writeheader()
                                for row in qs.values(*fieldnames):
                                    writer.writerow(row)
                                csv_data = csv_content.getvalue()
                            else:
                                csv_data = f"Aviso\nNão há dados para a tabela {table} entre as datas {start_date} e {end_date}\n"

                            zip_file.writestr(f"{table}.csv", csv_data)

            zip_buffer.seek(0)
            response = HttpResponse(zip_buffer, content_type='application/zip')
            response['Content-Disposition'] = 'attachment; filename="dados_selecionados.zip"'
        return response
 
def format_float_values(field):
    
    return field.str.replace('$', '').str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False).astype(float) 
  
def format_files_to_upload(data: pd.DataFrame, file_type: str) -> pd.DataFrame:
    
    if file_type == 'Aquisicao':
        
        columns_to_rename = {'cnpj_fundo': 'cnpj_fundo',
                             'SacadoCnpjCpf': 'sacado_cnpj_cpf',
                             'SacadoNome': 'sacado_nome',
                             'IdTituloVx': 'id_titulo',
                             'CampoChave': 'campo_chave',
                             'DataAquisicao': 'data_aquisicao',
                             'DataVencimento': 'data_vencimento',
                             'NumeroTitulo': 'numero_titulo',
                             'ValorAquisicao': 'valor_aquisicao',
                             'ValorNominalAtual': 'valor_nominal_original'}

        data = data.rename(columns_to_rename, axis=1)
        
        print('Columns for dataframe are: ', data.columns)
        
        data['data_aquisicao'] = pd.to_datetime(data['data_aquisicao'], format='%d/%m/%Y').dt.strftime('%Y-%m-%d')
        data['data_vencimento'] = pd.to_datetime(data['data_vencimento'], format='%d/%m/%Y').dt.strftime('%Y-%m-%d')
        data['valor_aquisicao'] = data['valor_aquisicao'].str.replace('$', '').str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False).astype(float)
        data['valor_nominal_original'] = data['valor_nominal_original'].str.replace('$', '').str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False).astype(float)
        
        data = data[columns_to_rename.values()]
        data['numero_titulo'] = data['numero_titulo'].astype(str)
        
        data = data.drop_duplicates()
        keys_count = data['campo_chave'].value_counts()
        duplicated_keys = keys_count[keys_count > 1].index.tolist()
        duplicated_keys_df = data[data['campo_chave'].isin(duplicated_keys)]
        unique_keys_df = data[~data['campo_chave'].isin(duplicated_keys)]
        
        return unique_keys_df, duplicated_keys_df
    
    if file_type == 'Liquidacao':
        
        columns_to_rename = {'CnpjFundo': 'cnpj_fundo',
                             'movimento': 'movimento',
                             'campo_chave': 'campo_chave',
                             'numero_titulo': 'numero_titulo',
                             'id_titulo_custod': 'id_titulo_custodiante',
                             'cpfcnpj_sacado': 'cpfcnpj_sacado',
                             'tipo_baixa': 'tipo_baixo',
                             'valor_nominal_baixa': 'valor_nominal_baixa',
                             'valor_pagamento': 'valor_pagamento',
                             'valor_desconto': 'valor_desconto',
                             'valor_tarifa': 'valor_tarifa',
                             'data_baixa_custod': 'data_baixa_custod',
                             'data_pagamento': 'data_pagamento',
                             'cnpj_fundo': 'cnpj_fundo'}
        
        data = data.rename(columns_to_rename, axis=1)
        
        for val in ['data_baixa_custod', 'data_pagamento']:
            if val in data.columns:
                data[val] = pd.to_datetime(data[val], format='%d/%m/%Y').dt.strftime('%Y-%m-%d')
                
        for val in ['valor_pagamento', 'valor_nominal_baixa', 'valor_desconto', 'valor_tarifa']:
            if val in data.columns:
                data[val] = data[val].astype(str).str.replace('$', '').str.strip().str.replace('.', '', regex=False).str.replace(',', '.', regex=False).astype(float)
        
        data = data[columns_to_rename.values()]
        
        data = data.drop_duplicates()
        keys_count = data['campo_chave'].value_counts()
        duplicated_keys = keys_count[keys_count > 1].index.tolist()
        duplicated_keys_df = data[data['campo_chave'].isin(duplicated_keys)]
        unique_keys_df = data[~data['campo_chave'].isin(duplicated_keys)]
        
        return unique_keys_df, duplicated_keys_df
    
    
def generate_query_estoque(cnpj_fundo, start_date):
    query_estoque = f"""
        WITH liquidacao_tb AS (
            SELECT campo_chave, SUM(valor_nominal_baixa) AS valor_nominal_baixa
            FROM public.liquidacao_manual
            WHERE cnpj_fundo = '{cnpj_fundo}'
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
            WHERE a.cnpj_fundo = '{cnpj_fundo}'
            AND a.data_aquisicao < '{start_date}'::date
        )
        SELECT DISTINCT 
            t.data_aquisicao,
            t.cnpj_fundo,
            t.sacado_cnpj_cpf,
            t.sacado_nome,
            t.id_titulo,
            t.data_vencimento,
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
        ORDER BY t.data_aquisicao ASC;
        """
        
    return query_estoque