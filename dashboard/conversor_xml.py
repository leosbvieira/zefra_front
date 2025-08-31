import openpyxl
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom.minidom import parseString
import datetime
from .constants import FILE_PATH
from django.contrib import messages
import pandas as pd
import xml.etree.ElementTree as ET
from xml.dom import minidom
import base64
from .data_transformation import DocumentFormatter
import os 

class LiquidacaoXmlGenerator:

    def __init__(self, path):
        self.path = path

    def prettify(self, elem):
        """Return a pretty-printed XML string for the Element."""
        rough_string = tostring(elem, 'utf-8')
        reparsed = parseString(rough_string)
        return reparsed.toprettyxml(indent="  ")

    def create_xml(self, forms_dict, output_filename='liquidacao_output.xml'):
        wb = openpyxl.load_workbook(self.path)
        sheet = wb.active
        
        # Create XML structure
        root = Element('Remessa')
        root.set('xmlns:xsi', "http://www.w3.org/2001/XMLSchema-instance")
        root.set('xmlns:xsd', "http://www.w3.org/2001/XMLSchema")
        
        SubElement(root, "Identificacao").text = "48"
        SubElement(root, "DataGeracao").text = datetime.datetime.today().strftime('%d/%m/%Y')
        fundo = SubElement(root, "Fundo")
        SubElement(fundo, "CNPJ").text = forms_dict['cnpj_fundo']
        SubElement(fundo, "Nome").text = forms_dict['nome_fundo']
        SubElement(root, "CNPJCustodiante").text = forms_dict['cnpj_custodiante']
        liquidacoes = SubElement(root, "Liquidacoes")
        liquidacao = SubElement(liquidacoes, "Liquidacao")
        cedente = SubElement(liquidacao, "Cedente")
        SubElement(cedente, "TipoPessoaMF").text = forms_dict['tipo_pessoa_cedente']
        SubElement(cedente, "CPFCNPJ").text = forms_dict['cpf_cnpj_cedente']
        SubElement(cedente, "Nome").text = forms_dict['nome_cedente']
        titulos = SubElement(cedente, "Titulos")
        
        for row in sheet.iter_rows(min_row=2, values_only=True):  # skip the header row
            titulo = SubElement(titulos, "Titulo")
            SubElement(titulo, "TipoAtivo").text = str(row[2])
            SubElement(titulo, "NumeroTitulo").text = row[3]
            SubElement(titulo, "NumeroControleParticipante").text = row[4]
            SubElement(titulo, "NumeroDocumento").text = row[4]
            SubElement(titulo, "CMC7")  # Empty in given example
            SubElement(titulo, "DataVencimento").text = row[5].strftime('%d/%m/%Y')
            SubElement(titulo, "ValorNominal").text = str(row[6]).replace(',', '.')
            SubElement(titulo, "FormaLiquidacao").text = '0' + str(row[8])  # Prepended 0 to make it '01'
            SubElement(titulo, "DataLiquidacao").text = row[5].strftime('%d/%m/%Y')
            SubElement(titulo, "ValorLiquidacao").text = str(row[7]).replace(',', '.')
            
            # Sacado information
            sacado = SubElement(titulo, "Sacado")
            SubElement(sacado, "TipoPessoaMF").text = "F"
            SubElement(sacado, "CPFCNPJ").text = row[0]
            SubElement(sacado, "Nome").text = row[1]
        
        # Write the XML to a file
        with open(f"{FILE_PATH}/{output_filename}", "w", encoding="utf-8") as xml_file:
            xml_file.write(self.prettify(root))

class AquisicaoXmlGenerator:

    def __init__(self, path):
        self.path = path

    def prettify(self, elem):
        rough_string = tostring(elem, 'utf-8')
        reparsed = parseString(rough_string)
        return reparsed.toprettyxml(indent="  ")

    def create_xml(self, forms_dict, output_filename='aquisicao_output.xml'):
        wb = openpyxl.load_workbook(self.path)
        sheet = wb.active

        # Create XML structure
        root = Element('Remessa', {
            'xmlns:xsi': "http://www.w3.org/2001/XMLSchema-instance",
            'xmlns:xsd': "http://www.w3.org/2001/XMLSchema"
        })
        SubElement(root, "Identificacao").text = "LAYOUT002"
        SubElement(root, "DataGeracao").text = datetime.datetime.today().strftime('%d/%m/%Y')

        fundo = SubElement(root, "Fundo")
        SubElement(fundo, "CNPJ").text = forms_dict['cnpj_fundo']
        SubElement(fundo, "Nome").text = forms_dict['nome_fundo']

        SubElement(root, "CNPJCustodiante").text = forms_dict['cnpj_custodiante']
        
        instrucoes = SubElement(root, "Instrucoes")
        aquisicoes = SubElement(instrucoes, "Aquisicoes")
        aquisicao = SubElement(aquisicoes, "Aquisicao")
        
        cedente = SubElement(aquisicao, "Cedente")
        SubElement(cedente, "TipoPessoaMF").text = forms_dict['tipo_pessoa_cedente']
        SubElement(cedente, "CPFCNPJ").text = forms_dict['cpf_cnpj_cedente']
        SubElement(cedente, "Nome").text = forms_dict['nome_cedente']
        SubElement(cedente, "Coobrigacao").text = forms_dict['coobrigacao']

        titulos = SubElement(cedente, "Titulos")
        
        i = 0
        for row in sheet.iter_rows(min_row=2, values_only=True):
            i += 1
            row = [str(cell) for cell in row]  # Convert all cell values to strings
            print(f"Linha atual: {i}")
            titulo = SubElement(titulos, "Titulo")

            sacado = SubElement(titulo, "Sacado")
            SubElement(sacado, "TipoPessoaMF").text = "F"
            SubElement(sacado, "CPFCNPJ").text = row[0]
            SubElement(sacado, "Nome").text = row[1]

            endereco = SubElement(sacado, "Endereco")
            SubElement(endereco, "CEP").text = row[2][:-3] + '-' + row[2][-3:]
            SubElement(endereco, "Logradouro").text = row[3].split(',')[0].strip()
            SubElement(endereco, "Numero").text = row[4]
            SubElement(endereco, "Complemento").text = row[5]
            SubElement(endereco, "Bairro").text = row[6]
            SubElement(endereco, "Municipio").text = row[7]
            SubElement(endereco, "UF").text = row[8]

            dados_titulos = SubElement(titulo, "DadosTitulos")
            SubElement(dados_titulos, "TipoAtivo").text = row[9]
            SubElement(dados_titulos, "NumeroControleParticipante").text = row[10]
            SubElement(dados_titulos, "NumeroDocumento").text = row[10]
            print(f'Data: {row[11]}')
            SubElement(dados_titulos, "DataEmissao").text = pd.to_datetime(row[11]).strftime('%d/%m/%Y')
            SubElement(dados_titulos, "DataAquisicao").text = pd.to_datetime(row[12]).strftime('%d/%m/%Y')
            SubElement(dados_titulos, "DataVencimento").text = pd.to_datetime(row[13]).strftime('%d/%m/%Y')
            SubElement(dados_titulos, "ValorPresente").text = row[16].replace(',', '.')
            SubElement(dados_titulos, "ValorNominal").text = row[14].replace(',', '.')
            SubElement(dados_titulos, "ValorCusto").text = row[15].replace(',', '.')

        with open(f"{FILE_PATH}/{output_filename}", "w", encoding="utf-8") as xml_file:
            xml_file.write(self.prettify(root))

class AditamentoXmlGenerator:
    
    def __init__(self, path):
        self.path = path
        print("Constructing AditamentoXmlGenerator...")
        
    def read_and_format_excel(self) -> pd.DataFrame:
        
        df = pd.read_excel(self.path)
        df = df.fillna("")
        df = df.astype(str)  
        df.replace({"NaT": ""}, inplace=True)# Fill NaN values with blank space
        df['unique_key'] = (df['NumeroDocumento'] + "_" + df["MotivoAditamento"] + "_" + df["Coobrigacao"] +
                            "_" + df["CPFCNPJ"] + "_" + df["Nome"] + "_" + df["CEP"] + "_" + df["Logradouro"] + 
                            "_" + df["Numero"] + "_" + df["Complemento"] + "_" + df["Bairro"] + "_" + 
                            df["Municipio"] + "_" + df["UF"] + df["TipoRemessa"])
        
        df["CPFCNPJ"] = df["CPFCNPJ"].apply(lambda x: DocumentFormatter(x).get_formatted_document())    
        return df.sort_values(["NumeroDocumento", "TipoRemessa"])  
        
    def prettify(self, elem):
        rough_string = tostring(elem, 'utf-8')
        reparsed = parseString(rough_string)
        return reparsed.toprettyxml(indent="  ")
    
    def create_xml(self, forms_dict, output_filename='aditamento_output.xml'):
        
        df = self.read_and_format_excel()
        
        XmlInputChecker(self.path, "Aditamento").call_input_checker()
        
        root = ET.Element('RemessaAditamento')
        
        fundo_cnpj = ET.SubElement(root, 'FundoCNPJ')
        fundo_cnpj.text = DocumentFormatter(forms_dict["cnpj_fundo"]).get_formatted_document()
        
        contratos = ET.SubElement(root, 'Contratos')
        
        for unique_key in df['unique_key'].unique():
            
            df_unique = df[df["unique_key"] == unique_key]
            
            contrato = ET.SubElement(contratos, 'Contrato')
            
            # Define a helper function to add XML elements only if they have values
            def add_xml_element(parent, tag, value):
                if value == "":
                    pass
                else:
                    element = ET.SubElement(parent, tag)
                    element.text = value
            
            add_xml_element(contrato, 'NumeroDocumento', df_unique["NumeroDocumento"].iloc[0])
            add_xml_element(contrato, 'MotivoAditamento', df_unique["MotivoAditamento"].iloc[0])
            
            add_xml_element(contrato, 'ZipLastrosBase64', 'base64dosLastros')
            add_xml_element(contrato, 'Coobrigacao', df_unique["Coobrigacao"].iloc[0])
            
            sacado = ET.SubElement(contrato, 'Sacado')
            add_xml_element(sacado, 'CPFCNPJ', df_unique['CPFCNPJ'].iloc[0])
            add_xml_element(sacado, 'Nome', df_unique['Nome'].iloc[0])

            endereco = ET.SubElement(sacado, 'Endereco')
            add_xml_element(endereco, 'CEP', df_unique['CEP'].iloc[0])
            add_xml_element(endereco, 'Logradouro', df_unique['Logradouro'].iloc[0])
            add_xml_element(endereco, 'Numero', df_unique['Numero'].iloc[0])
            add_xml_element(endereco, 'Complemento', df_unique['Complemento'].iloc[0])
            add_xml_element(endereco, 'Bairro', df_unique['Bairro'].iloc[0])
            add_xml_element(endereco, 'Municipio', df_unique['Municipio'].iloc[0])
            add_xml_element(endereco, 'UF', df_unique['UF'].iloc[0])
            
            if df_unique['TipoRemessa'].iloc[0] == 'ALTERAR':
                alteracoes_titulos = ET.SubElement(contrato, 'AlteracoesTitulos')
            elif df_unique['TipoRemessa'].iloc[0] == 'INCLUIR':
                inclusoes_titulos = ET.SubElement(contrato, 'InclusoesTitulos')
            elif df_unique['TipoRemessa'].iloc[0] == 'EXCLUIR':
                remocoes_titulos = ET.SubElement(contrato, 'RemocoesTitulos')

            for _, row in df_unique.iterrows():
                tipo_remessa = row['TipoRemessa'].lower()  # Convert to lowercase for easier comparison

                if tipo_remessa == 'alterar':
                    alteracao_titulo = ET.SubElement(alteracoes_titulos, 'AlteracaoTitulo')
                    add_xml_element(alteracao_titulo, 'NumeroControleParticipante', row['NumeroControleParticipante'])
                    add_xml_element(alteracao_titulo, 'DataVencimento', row['DataVencimento'])
                    add_xml_element(alteracao_titulo, 'ValorPresente', str(row['ValorPresente']))
                    add_xml_element(alteracao_titulo, 'ValorNominal', str(row['ValorNominal']))
                    add_xml_element(alteracao_titulo, 'TipoAtivo', row['TipoAtivo'].upper())

                elif tipo_remessa == 'incluir':
                    inclusao_titulo = ET.SubElement(inclusoes_titulos, 'InclusaoTitulo')
                    add_xml_element(inclusao_titulo, 'NumeroControleParticipante', row['NumeroControleParticipante'])
                    add_xml_element(inclusao_titulo, 'TipoAtivo', row['TipoAtivo'].upper())
                    add_xml_element(inclusao_titulo, 'DataVencimento', row['DataVencimento'])
                    add_xml_element(inclusao_titulo, 'ValorPresente', str(row['ValorPresente']))
                    add_xml_element(inclusao_titulo, 'ValorNominal', str(row['ValorNominal']))

                    if row["CampoCustomizado1"] != "" or row["CampoCustomizado2"] != "":
                        campos_customizados = ET.SubElement(inclusao_titulo, 'CamposCustomizados')
                        add_xml_element(campos_customizados, 'Campo1', row['CampoCustomizado1'])
                        add_xml_element(campos_customizados, 'Campo2', row['CampoCustomizado2'])

                    if row["CampoAdicional1"] != "" or row["CampoAdicional2"] != "" or row["CampoAdicional3"] != "" or row["CampoAdicional4"] != "":
                        campos_adicionais = ET.SubElement(inclusao_titulo, 'CamposAdicionais')
                        add_xml_element(campos_adicionais, 'Campo1', row['CampoAdicional1'])
                        add_xml_element(campos_adicionais, 'Campo2', row['CampoAdicional2'])
                        add_xml_element(campos_adicionais, 'Campo3', row['CampoAdicional3'])
                        add_xml_element(campos_adicionais, 'Campo4', row['CampoAdicional3'])

                elif tipo_remessa == 'remover':
                    add_xml_element(remocoes_titulos, 'NumeroControleParticipante', row['NumeroControleParticipante'])

        with open(f"{FILE_PATH}/{output_filename}", "w", encoding="utf-8") as xml_file:
            xml_file.write(self.prettify(root))

class XmlAditamentoInputChecker:
    
    def __init__(self, filename: str):
        self.filename = filename
    
    def check_motivo_aditamento_input(self) -> str:
        
        valid_inputs = list(map(lambda x: x.lower().strip(), [
            'Renegociação - Fluxos de pagamentos',
            'Renegociação - Mudanças de características',
            'Atualização de legislação ou regulação',
            'Correção de dados'
        ]))
        
        df = pd.read_excel(os.path.join(FILE_PATH, self.filename))
        motivo_aditamento_inputs = list(map(lambda x: x.lower(), df['MotivoAditamento'].unique()))
    
        invalid_input = [input for input in motivo_aditamento_inputs if input.lower().strip() not in valid_inputs]
        
        if invalid_input:
            return f"O campo MotivoAditamento recebeu o valor {invalid_input[0]} e só aceita os valores {valid_inputs}"
        
    def check_tipo_ativo(self) -> str:
        
        valid_inputs = [
            "CC",
            "CCB",
            "CCI",
            "CDB",
            "CH",
            "CPR",
            "CRA",
            "CRI",
            "CD",
            "CT",
            "CF",
            "DBN",
            "DC",
            "DM",
            "DS",
            "MP",
            "NC",
            "NS",
            "NP"
        ]
        
        df = pd.read_excel(os.path.join(FILE_PATH, self.filename))
        tipo_ativo_inputs = df["TipoAtivo"].dropna().unique()
        
        invalid_input = [input for input in tipo_ativo_inputs if input.upper().strip() not in valid_inputs]
        
        if invalid_input:
            return f"O campo TipoAtivo recebeu o valor {invalid_input[0]} e só aceita os valores {valid_inputs}"
        
    def check_coobrigacao(self) -> str:
        
        valid_inputs = [
            'CEDENTE',
            'SACADO'
        ]
        
        df = pd.read_excel(os.path.join(FILE_PATH, self.filename))
        coobrigacao_inputs = list(map(lambda x: x.upper(), df["Coobrigacao"].dropna().unique()))
        
        invalid_input = [input for input in coobrigacao_inputs if input.strip() not in valid_inputs]
        
        if invalid_input:
            return f"O campo Coobrigacao recebeu o valor {invalid_input[0]} e só aceita os valores {valid_inputs}"
        
    def check_mandatory_fields(self) -> str:
    
        mandatory_fields = [
            'NumeroDocumento',
            'MotivoAditamento',
            'CPFCNPJ',
            'Nome',
            'CEP',
            'Logradouro',
            'Numero',
            'Bairro',
            'Municipio',
            'UF'
        ]
        
        df = pd.read_excel(os.path.join(FILE_PATH, self.filename))
        
        for field in mandatory_fields:
            
            if df[field].isnull().sum() > 0:
                null_line = df.loc[df[field].isnull()][field].index[0] + 1
                return f"O campo {field} não pode ser nulo. Verifique a linha {null_line}"
            
    def call_fields_checker(self) -> str:
        
        error_message = self.check_motivo_aditamento_input()
        if error_message:
            return error_message 
        
        error_message = self.check_coobrigacao()
        if error_message:
            return error_message
        
        error_message = self.check_tipo_ativo()
        if error_message:
            return error_message
        
        error_message = self.check_mandatory_fields()
        if error_message:   
            return error_message

class XmlInputChecker:
    
    def __init__(self, filename, file_type):
        self.filename = filename
        self.file_type = file_type
        
    def check_liquidacao_input(self) -> str:
        
        df = pd.read_excel(os.path.join(FILE_PATH, self.filename))

        if "ValorLiquidacao" not in df.columns:
            return 'Este é o conversor do arquivo de Liquidação, selecione template correto.'
    
    def check_aquisicao_input(self) -> str:
        
        df = pd.read_excel(os.path.join(FILE_PATH, self.filename))
        
        if "ValorPresente" not in df.columns:
            return 'Este é o conversor do arquivo de Aquisição, selecione o template correto.'
        
    def call_input_checker(self) -> str:
        error_message = None
        if self.file_type == "Aquisicao":
            error_message = self.check_aquisicao_input()
        elif self.file_type == "Liquidacao":
            error_message = self.check_liquidacao_input()
        elif self.file_type == "Aditamento":
            error_message  = XmlAditamentoInputChecker(self.filename).call_fields_checker()
        
        return error_message 