from django.core.management.base import BaseCommand
import pandas as pd
import datetime
from dashboard.models import CnabRules
from .constants import FILE_PATH
import math

class GenerateTemplate:

    def __init__(self, filename=f"cnab_template_{datetime.datetime.today().strftime('%Y%m%d')}.xlsx"):
        self.filename=filename

    def create_primary_key(self, dfs_list):

        formated_dfs = []
        for df in dfs_list:
            df['primary_key'] = df['Num'].astype(str).str.strip() + ' - ' + df['Nome do campo']
            formated_dfs.append(df)

        return formated_dfs

    def create_xlsx_template(self, body_rules_df: pd.DataFrame, header_rules_df: pd.DataFrame):
        
        body_rules_df, header_rules_df = self.create_primary_key([body_rules_df, header_rules_df])
        body_template = body_rules_df['primary_key'].to_frame().set_index('primary_key').T
        header_template = header_rules_df['primary_key'].to_frame().set_index('primary_key').T
        
        if '.xlsx' not in self.filename:
            self.filename = f'{self.filename}.xlsx'

        filepath = FILE_PATH
        print(f'header columns: {header_template.columns}')
        print(f'body columns: {body_template.columns}')
        with pd.ExcelWriter(f"{filepath}{self.filename}") as writer:
            header_template.to_excel(writer, sheet_name='CnabHeader', index=False)
            body_template.to_excel(writer, sheet_name='CnabBody', index=False)

class FormattingCnabTemplate:

    def __init__(self, template_df: pd.DataFrame = None):
        self.template_df = template_df

    def formatting_numbers(self, rules_df: pd.DataFrame):

        num_columns = rules_df[rules_df['Tip.(dig.)'].str.split('(').str[0] == '9']['primary_key'].unique()
        num_columns = [col for col in num_columns if 'Data' not in col]
        for col in num_columns:
            try:
                self.template_df[col] = self.template_df[col].apply(lambda x: str(x).replace(',', '.')).astype(float)
            except:
                self.template_df[col] = self.template_df[col].apply(lambda x: str(x).replace(',', '.'))
                
        return self.template_df

    def formatting_date_fields(self, date):
       
        date = date[:10]
        date_list = date.split('-')
        year = date_list[0][2:]
        return f'{date_list[-1]}{date_list[1]}{year}'

    def formatting_data_types(self, df: pd.DataFrame):

        for col in df.select_dtypes('datetime').columns:
    
            df[col] = df[col].apply(lambda x: x.strftime('%d-%m-%Y')).apply(self.formatting_date_fields)
            
        return df 
    
    def apply_formatting(self):

        formated_template = self.formatting_data_types(self.template_df)
        return formated_template

class FormattingCnabRulesFile:

    def __init__(self, rules_df):
        self.rules_df = rules_df

    def create_primary_key(self, df):
        
        df['primary_key'] = df['Num'].astype(str).str.strip() + ' - ' + df['Nome do campo'].str.strip()
        return df
    
    def apply_formatting(self):

        formated_df = self.create_primary_key(self.rules_df)
        return formated_df

class CnabRulesApplier:

    def content_rule(self, conteudo_regra_cnab, header, col, index, tipo_digito, trailer=False):

        VALUES_TO_AUTOFILL = ['1', 1, 0, '0', '2', 2, '01', 'MX', '000001', 'REMESSA', 'COBRANCA', '00']

        if trailer:

            if conteudo_regra_cnab == '9':
                conteudo_regra_cnab = '9'
            elif conteudo_regra_cnab == 'Branco':
                conteudo_regra_cnab = ' '
            else:
                conteudo_regra_cnab = 'error'

        else:
            if str(header[col].values[index]) != '' and str(header[col].values[index]) != 'nan':
                conteudo_regra_cnab = str(header[col].values[index])
            elif conteudo_regra_cnab in VALUES_TO_AUTOFILL:
                pass
            elif conteudo_regra_cnab == 'Zero' or conteudo_regra_cnab == 'Zeros':
                conteudo_regra_cnab = '0'
            elif conteudo_regra_cnab == 'Branco':
                conteudo_regra_cnab = ' '
            elif conteudo_regra_cnab == '' and header[col].values[index] == 'nan' and tipo_digito == '9':
                conteudo_regra_cnab = '0'
            elif conteudo_regra_cnab == '' and header[col].values[index] == 'nan' and tipo_digito == 'X':
                conteudo_regra_cnab = ' '
            elif conteudo_regra_cnab == '' or conteudo_regra_cnab not in VALUES_TO_AUTOFILL and str(header[col].values[index]) == 'nan' and tipo_digito == '9':
                conteudo_regra_cnab = '0'
            elif conteudo_regra_cnab == '' or conteudo_regra_cnab not in VALUES_TO_AUTOFILL and str(header[col].values[index]) == 'nan' and tipo_digito == 'X':
                conteudo_regra_cnab = ' '
            elif conteudo_regra_cnab == 'nan':
                conteudo_regra_cnab = '0'
            else:
                conteudo_regra_cnab = '0'

        return conteudo_regra_cnab

    def size_rule(self, conteudo_regra_cnab, tamanho, tipo_digito):


        if len(conteudo_regra_cnab) < tamanho and tipo_digito == '9':
            #print('Size rule1')
            conteudo_regra_cnab = '0' * (tamanho - len(conteudo_regra_cnab)) + conteudo_regra_cnab
        elif len(conteudo_regra_cnab) < tamanho and tipo_digito == 'X':
            #print('Size rule2')
            conteudo_regra_cnab = conteudo_regra_cnab + ' ' * (tamanho - len(conteudo_regra_cnab))
        elif len(conteudo_regra_cnab) > tamanho:
            #print('Size rule3')
            conteudo_regra_cnab = conteudo_regra_cnab[:tamanho]

        return conteudo_regra_cnab

    def numeric_formatting_rule(self, conteudo_regra_cnab, tipo_digito):

        conteudo_regra_cnab = str(conteudo_regra_cnab)
        if tipo_digito == '9':
            #print('numeric formatting rule applied')
            conteudo_regra_cnab = conteudo_regra_cnab.replace(',', '').replace('%', '').replace('.', '')

        return conteudo_regra_cnab
    
    def formatting_decimals_values(self, conteudo_regra_cnab):
        if '.' in conteudo_regra_cnab:
            decimals_values = len(conteudo_regra_cnab.split('.')[-1])
        elif ',' in conteudo_regra_cnab:
            decimals_values = len(conteudo_regra_cnab.split(',')[-1])
        else:
            decimals_values = 0

        if decimals_values < 2:
            conteudo_regra_cnab = f"{conteudo_regra_cnab}{'0' * (2 - decimals_values)}"
        
        return conteudo_regra_cnab

    def apply_rules(self, conteudo_regra_cnab, header, col, tamanho, tipo_digito, index, trailler=False):

        conteudo_regra_cnab = self.content_rule(conteudo_regra_cnab, header, col, index, tipo_digito, trailler)

        if col in ['29 - Valor do título (face) (Valor nominal)', '40 - Valor presente da parcela (Valor de aquisição)']:
            print(f'Conteudo regra_cnab antes de entrar ')
            conteudo_regra_cnab = self.formatting_decimals_values(conteudo_regra_cnab)

        conteudo_regra_cnab = self.numeric_formatting_rule(conteudo_regra_cnab, tipo_digito)

        return conteudo_regra_cnab

class CnabGenerator:
    
    def __init__(self, header_rules: pd.DataFrame, body_rules: pd.DataFrame, trailer_rules: pd.DataFrame, header_xlsx_template: pd.DataFrame, body_xlsx_template: pd.DataFrame, filename: str=f"cnab_{datetime.datetime.today().strftime('%Y%m%d')}"):
        self.header_rules = header_rules
        self.body_rules = body_rules
        self.trailer_rules = trailer_rules
        self.header_xlsx_template = header_xlsx_template
        self.body_xlsx_template = body_xlsx_template
        self.filename = filename

    def create_cnab_header(self):
        
        header_template_xlsx, regra_cnab = self.header_xlsx_template, self.header_rules
        # header_template_xlsx = FormattingCnabTemplate(header_template_xlsx).apply_formatting()
        index = 0
        header_string = ''
        for col in header_template_xlsx.columns:

            linha_regra = regra_cnab[regra_cnab['primary_key'] == col.strip()]
            conteudo_regra_cnab = linha_regra['Conteúdo'].values[0]
            tamanho = linha_regra['Tam.'].values[0]
            tipo_digito = linha_regra['Tip.(dig.)'].values[0].split('(')[0]
            mandatory = linha_regra['Obrig.'].values[0]
            
            conteudo_regra_cnab = CnabRulesApplier().apply_rules(conteudo_regra_cnab, header_template_xlsx, col, tamanho, tipo_digito, index, trailler=False)

            if ('data' in col or 'Data' in col) and conteudo_regra_cnab != '0' and conteudo_regra_cnab != '' and conteudo_regra_cnab != ' ':
                formato_data = FormattingCnabTemplate().formatting_date_fields(conteudo_regra_cnab)
            
            TemplateInputsChecker(rules_df=self.header_rules, template_df=self.header_xlsx_template).validate_inputs(conteudo_regra_cnab, col, index, mandatory, tipo_digito, True)
            conteudo_regra_cnab = CnabRulesApplier().size_rule(conteudo_regra_cnab, tamanho, tipo_digito)

            if ('data' in col or 'Data' in col) and conteudo_regra_cnab != '0' and conteudo_regra_cnab != '' and conteudo_regra_cnab != ' ':
                header_string += formato_data
            else:
                header_string += conteudo_regra_cnab

        if not '.txt' in self.filename:
            self.filename = f'{self.filename}.txt'
        
        print('Header rules applied. Creating txt file...')
        with open(f"{FILE_PATH}{self.filename}", 'w') as f:
            f.write(header_string)   
        
        return header_string

    def create_cnab_body(self):
    
        detalhe_template_xlsx, regra_detalhe = self.body_xlsx_template, self.body_rules
        sequential_number = 2
        
        if not '.txt' in self.filename:
            self.filename = f'{self.filename}.txt'

        for index, row in detalhe_template_xlsx.iterrows():

            detalhe_string = ''
            for col in row.index:

                linha_regra = regra_detalhe[regra_detalhe['primary_key'] == col.strip()]
                conteudo_regra_cnab = linha_regra['Conteúdo'].values[0]
                tamanho = linha_regra['Tam.'].values[0]
                tipo_digito = linha_regra['Tip.(dig.)'].values[0].split('(')[0]
                mandatory = linha_regra['Obrig.'].values[0]

                

                # if col == '37 - Tipo de pessoa do cedente':
                #     print(f'conteudo cnab antes de todas as regras: {conteudo_regra_cnab}, {len(conteudo_regra_cnab)}')

                conteudo_regra_cnab = CnabRulesApplier().apply_rules(conteudo_regra_cnab, detalhe_template_xlsx, col, tamanho, tipo_digito, index, trailler=False)

                if col in ['29 - Valor do título (face) (Valor nominal)', '40 - Valor presente da parcela (Valor de aquisição)']:
                    print(f'conteudo regra cnab antes da regra: {conteudo_regra_cnab}')

                # if col == '37 - Tipo de pessoa do cedente':
                #     print(f'conteudo cnab depois de todas as regras, exceto tamanho: {conteudo_regra_cnab}, {len(conteudo_regra_cnab)}')

                if ('data' in col or 'Data' in col) and conteudo_regra_cnab != '0' and conteudo_regra_cnab != '' and conteudo_regra_cnab != ' ':
                    formato_data = FormattingCnabTemplate().formatting_date_fields(conteudo_regra_cnab)

                TemplateInputsChecker(rules_df=self.body_rules, template_df=self.body_xlsx_template).validate_inputs(conteudo_regra_cnab, col, index, mandatory, tipo_digito, False)
                conteudo_regra_cnab = CnabRulesApplier().size_rule(conteudo_regra_cnab, tamanho, tipo_digito)

                # if col == '37 - Tipo de pessoa do cedente':
                #     print(f'conteudo cnab depois da regra tamanho: {conteudo_regra_cnab}, {len(conteudo_regra_cnab)}')

                if col == '37 - Tipo de pessoa do cedente':
                    conteudo_regra_cnab = f'0{conteudo_regra_cnab}'.replace(' ', '')

                if col == '16 - Identificação do título no banco':
                    conteudo_regra_cnab = conteudo_regra_cnab.replace(' ', '0')

                if col in ['29 - Valor do título (face) (Valor nominal)', '40 - Valor presente da parcela (Valor de aquisição)']:
                    #print('conteudo da regra cnab está menor do que a regra.')
                    print(f'Conteudo regra cnab: {conteudo_regra_cnab}, tamanho regra: {tamanho}, tamanho do conteudo: {len(conteudo_regra_cnab)}')
                    conteudo_regra_cnab = f'{conteudo_regra_cnab}{"0" * (tamanho - len(conteudo_regra_cnab))}'

                if col.split('-')[-1].strip() == 'Nº sequencial do registro':
                    conteudo_regra_cnab = str(sequential_number)
                    conteudo_regra_cnab = f"{'0' * (tamanho - len(conteudo_regra_cnab))}{conteudo_regra_cnab}"

                if ('data' in col or 'Data' in col) and (conteudo_regra_cnab != '0' * tamanho) and (conteudo_regra_cnab != '' * tamanho) and (conteudo_regra_cnab != ' ' * tamanho):
                    detalhe_string += formato_data
                else:
                    detalhe_string += conteudo_regra_cnab

            sequential_number += 1
            
            with open(f"{FILE_PATH}{self.filename}", 'a') as file:
                file.write('\n' + detalhe_string)

    def create_cnab_trailler(self):
        print('Create cnab trailler called')
        body_template, trailler_rules = self.body_xlsx_template, self.trailer_rules

        last_register = len(body_template) + 2
        trailler_string = ''
        for index, row in trailler_rules.iterrows():
            if row['Nome do campo'] == 'Número sequencial de registro':
                cnab_content = str(last_register)
                tipo_digito = row['Tip.(dig.)'].split('(')[0]
                tamanho = row['Tam.']
                cnab_content = CnabRulesApplier().size_rule(cnab_content, tamanho, tipo_digito)
                
            else:
                cnab_content = row['Conteúdo']
                tipo_digito = row['Tip.(dig.)'].split('(')[0]
                tamanho = row['Tam.']
                cnab_content = CnabRulesApplier().content_rule(cnab_content, '', '', 0, tipo_digito, True)
                cnab_content = CnabRulesApplier().size_rule(cnab_content, tamanho, tipo_digito)
            
            trailler_string += cnab_content

        print('Wrinting info to cnabfile')
        with open(f"{FILE_PATH}{self.filename}", 'a') as file:
            file.write('\n' + trailler_string)

        return trailler_string
                
    def create_cnab(self):
        print('Creating cnab...')
        self.create_cnab_header()
        self.create_cnab_body()
        self.create_cnab_trailler()
        return self.filename

class TemplateInputsChecker:
    
    def __init__(self, rules_df=None, template_df=None):
        self.rules_df = rules_df
        self.template_df = template_df
                        
    def check_mandatory_fields(self, content_regra_cnab, col, mandatory, header=False):

        VALID_VALUES_TO_AUTOFILL = ['1', 1, 0, '0', '2', 2, '01', 'MX', '000001', 'REMESSA', 'COBRANCA', 'Branco', 'Zero', 'Zeros']

        if mandatory == 'Sim' and col != '51 - Nº sequencial do registro':
            if (pd.isnull(content_regra_cnab) or content_regra_cnab == '' or content_regra_cnab == ' ') and self.rules_df[self.rules_df['primary_key'] == col]['Conteúdo'].values[0] not in VALID_VALUES_TO_AUTOFILL:
                line_not_filled = self.template_df[col].isnull().index.min() + 2
                if header:
                    raise ValueError(f"Linha {line_not_filled} da coluna {col} do arquivo header não está com os valores preenchidos")
                else:
                    raise ValueError(f"Linha {line_not_filled} da coluna {col} do arquivo body não está com os valores preenchidos")
                        
    def check_input_type(self, content_regra_cnab, tipo_digito, col, index, mandatory, header=False):
        VALID_VALUES_TO_AUTOFILL = ['1', 1, 0, '0', '2', 2, '01', 'MX', '000001', 'REMESSA', 'COBRANCA', '9', 9, 'Zero', 'Zeros']
        if content_regra_cnab not in VALID_VALUES_TO_AUTOFILL and mandatory == 'Sim':
            if tipo_digito == '9' and not content_regra_cnab.isnumeric() and 'data' not in col and 'Data' not in col:
                if header:
                    raise ValueError(f"Linha {index + 2} da coluna {col} do arquivo header foi preenchido com caractere inválido.")
                else:
                    raise ValueError(f"Linha {index + 2} da coluna {col} do arquivo body foi preenchido com caractere inválido.")
            else:
                pass

    def check_date_fields(self, content_regra_cnab, col, index, mandatory, header=False):
        if 'data' in col or 'Data' in col:
            if (content_regra_cnab == '' or content_regra_cnab == ' ' or pd.isnull(content_regra_cnab) or content_regra_cnab == '0') and mandatory != 'Sim':
                pass
            else:
                content_regra_cnab = content_regra_cnab[:10]
                try:
                    datetime.datetime.strptime(content_regra_cnab, '%Y-%m-%d')
                except:
                    if header:
                        raise ValueError(f'Linha {index + 2} da coluna {col} do arquivo header está com o formato errado, favor corrigir para YYYY-MM-DD')
                    else:
                        raise ValueError(f'Linha {index + 2} da coluna {col} do arquivo body está com o formato errado, favor corrigir para YYYY-MM-DD')
        else:
            pass

    def validate_inputs(self, content_regra_cnab, col, index, mandatory, tipo_digito, header):
        self.check_mandatory_fields(content_regra_cnab, col, mandatory, header)
        self.check_input_type(content_regra_cnab, tipo_digito, col, index, mandatory, header)
        self.check_date_fields(content_regra_cnab, col, index, mandatory, header)