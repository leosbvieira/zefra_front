from django.core.management.base import BaseCommand
import pandas as pd
import datetime
from dashboard.models import CnabRules

class GenerateTemplate:

    def __init__(self, header_rules_df, body_rules_df, filename=f"cnab_template_{datetime.datetime.today().strftime('%Y%m%d')}.xlsx"):
        self.header_rules_df = header_rules_df
        self.body_rules_df = body_rules_df

    def create_xlsx_template(self, body_rules_df: pd.DataFrame, header_rules_df: pd.DataFrame):
        
        body_template = body_rules_df['primary_key'].to_frame().set_index('primary_key').T
        header_template = header_rules_df['primary_key'].to_frame().set_index('primary_key').T
        
        if '.xlsx' not in self.filename:
            self.filename = f'{self.filename}.xlsx'

        with pd.ExcelWriter(self.filename) as writer:
            header_template.to_excel(writer, sheet_name='CnabHeader', index=False)
            body_template.to_excel(writer, sheet_name='CnabBody', index=False)

class FormattingCnabTemplate:

    def __init__(self, template_df):
        self.template_df = template_df

    def formatting_date_fields(self, date):
    
        date_list = date.split('-')
        year = date_list[-1][2:]
        return f'{date_list[0]}{date_list[1]}{year}'

    def formatting_data_types(self, df):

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

        VALUES_TO_AUTOFILL = ['1', 1, 0, '0', '2', 2, '01', 'MX', '000001', 'REMESSA', 'COBRANCA']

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
            conteudo_regra_cnab = conteudo_regra_cnab.replace(',', '').replace('%', '')

        return conteudo_regra_cnab

    def apply_rules(self, conteudo_regra_cnab, header, col, tamanho, tipo_digito, index, trailler=False):

        conteudo_regra_cnab = self.content_rule(conteudo_regra_cnab, header, col, index, tipo_digito, trailler)
        conteudo_regra_cnab = self.numeric_formatting_rule(conteudo_regra_cnab, tipo_digito)
        conteudo_regra_cnab = self.size_rule(conteudo_regra_cnab, tamanho, tipo_digito)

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
        index = 0
        header_string = ''
        for col in header_template_xlsx.columns:

            linha_regra = regra_cnab[regra_cnab['primary_key'] == col.strip()]
            conteudo_regra_cnab = linha_regra['Conteúdo'].values[0]
            tamanho = linha_regra['Tam.'].values[0]
            tipo_digito = linha_regra['Tip.(dig.)'].values[0].split('(')[0]
            conteudo_regra_cnab = CnabRulesApplier().apply_rules(conteudo_regra_cnab=conteudo_regra_cnab, header=header_template_xlsx, col=col, tamanho=tamanho, tipo_digito=tipo_digito, index=index)
            #print(conteudo_regra_cnab, len(conteudo_regra_cnab), tamanho)
            header_string += conteudo_regra_cnab

        if not '.txt' in self.filename:
            self.filename = f'{self.filename}.txt'
        
        print('Header rules applied. Creating txt file...')
        with open(self.filename, 'w') as f:
            f.write(header_string)   
        
        return header_string

    def create_cnab_body(self):
    
        detalhe_template_xlsx, regra_detalhe = self.body_xlsx_template, self.body_rules
        sequential_number = 2
        
        if not '.txt' in self.filename:
                self.filename = f'{self.filename}.txt'

        for idx, row in detalhe_template_xlsx.iterrows():

            detalhe_string = ''
            for col in row.index:
                linha_regra = regra_detalhe[regra_detalhe['primary_key'] == col.strip()]
                conteudo_regra_cnab = linha_regra['Conteúdo'].values[0]
                tamanho = linha_regra['Tam.'].values[0]
                tipo_digito = linha_regra['Tip.(dig.)'].values[0].split('(')[0]

                conteudo_regra_cnab = CnabRulesApplier().apply_rules(conteudo_regra_cnab=conteudo_regra_cnab, header=detalhe_template_xlsx, col=col, tamanho=tamanho, tipo_digito=tipo_digito, index=idx)

                if col.split('-')[-1].strip() == 'Nº sequencial do registro':
                    conteudo_regra_cnab = str(sequential_number)
                    conteudo_regra_cnab = f"{'0' * (tamanho - len(conteudo_regra_cnab))}{conteudo_regra_cnab}"

                detalhe_string += conteudo_regra_cnab

            sequential_number += 1
            
            with open(self.filename, 'a') as file:
                file.write('\n' + detalhe_string)

    def create_cnab_trailler(self):
        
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
        
        with open(self.filename, 'a') as file:
            file.write('\n' + trailler_string)

        return trailler_string
                
    def create_cnab(self):
        
        self.create_cnab_header()
        self.create_cnab_body()
        return self.filename

class Command(BaseCommand):

    def handle(self, *options, **args):

        data = {
            'Num': [1, 2, 3],
            'Nome do campo': ['Identificação registro', 'Branco', 'Número sequencial de registro'],
            'Início': [1, 2, 439],
            'Fim': [1, 438, 444],
            'Tam.': [1, 437, 6],
            'Obrig.': ['Sim', 'Sim', 'Sim'],
            'Tip.(dig.)': ['9(1)', 'X(437)', '9(6)'],
            'Dec.': ['', '', ''],
            'Conteúdo': [
                '9', 
                'Branco', 
                'Nº sequencial do último registro'
            ]
        }

        cnab_trailler_rule = pd.DataFrame(data)
        
        cnab_header_rule = pd.read_csv('cnab_444_header_rule.csv').drop('Unnamed: 0', axis=1).fillna(' ')
        cnab_header_template = pd.read_csv('header_template.csv').drop('Unnamed: 0', axis=1)
        cnab_header_rule.rename({'4- Código do Serviço':'4 - Código de Serviço', '15 - Número da agencia do banco':'15 - Número da agencia do banco'}, axis=1, inplace=True)
        
        cnab_body_rule = pd.read_csv('cnab_444_body_rule.csv').drop('Unnamed: 0', axis=1).fillna(' ')
        cnab_body_template = pd.read_csv('body_template.csv').drop('Unnamed: 0', axis=1)
        
        cnab_header_rule = FormattingCnabRulesFile(cnab_header_rule).apply_formatting()
        cnab_body_rule = FormattingCnabRulesFile(cnab_body_rule).apply_formatting()

        cnab_header_template = FormattingCnabTemplate(cnab_header_template).apply_formatting()
        cnab_body_template = FormattingCnabTemplate(cnab_body_template).apply_formatting()
        
        cnab_header_json = cnab_header_rule.to_json().encode('utf-8')
        cnab_body_json = cnab_body_rule.to_json().encode('utf-8')
        cnab_trailler_json = cnab_trailler_rule.to_json().encode('utf-8')
        
        if not CnabRules.objects.filter(layout='444 - Indigo').exists():
            cnab_rules = CnabRules(
                layout='444 - Indigo',
                header_rules=cnab_header_json,
                body_rules=cnab_body_json,
                trailler_rules=cnab_trailler_json
            )
            cnab_rules.save()