from dashboard.models import CotasFundo, Receber, Pagar, Disponibilidade, CotasAplicadas, Compromissada, ExtratoBanco, BancoFundo, ArquivoAquisicao, ArquivoLiquidacao
from dashboard.data_transformation import FormatDataToUpload
import pandas as pd
import numpy as np
from abc import abstractmethod
import decimal 
from datetime import datetime


class UploadBase:

    def __init__(self, df: pd.DataFrame):

        self.df = df

    @abstractmethod
    def upload(self):
        pass

class UploadAquisicao(UploadBase):
    
    def __init__(self, response, cnpj_fundo: str):
        self.response = response
        self.cnpj_fundo = cnpj_fundo

    def upload_table(self):
        
        i = 0
        size = len(self.response)
        for row in self.response:
            i += 1
            # cnpj_fundo = row['cnpjFundo']
            cedente_cnpj_cpf = row['CedenteCnpjCpf'].replace('.', '').replace('-', '').replace('/', '')
            cedente_nome = row['CedenteNome']
            sacado_cnpj_cpf = row['SacadoCnpjCpf'].replace('.', '').replace('-', '').replace('/', '')
            sacado_nome = row['SacadoNome']
            id_titulo_vx = row['IdTituloVx']
            tipo_ativo = row['TipoAtivo']
            data_emissao = pd.to_datetime(row['DataEmissao'], format='%d/%m/%Y').strftime('%Y-%m-%d') if row['DataEmissao'] else None
            data_aquisicao = pd.to_datetime(row['DataAquisicao'], format='%d/%m/%Y').strftime('%Y-%m-%d') if row['DataAquisicao'] else None
            data_vencimento = pd.to_datetime(row['DataVencimento'], format='%d/%m/%Y').strftime('%Y-%m-%d') if row['DataVencimento'] else None
            numero_titulo = row['NumeroTitulo'].split('-')[0]
            numero_parcela = FormatDataToUpload().format_installments(row['NumeroTitulo'], row['CedenteNome'])
            campo_chave = row['CampoChave']
            valor_aquisicao = row['ValorAquisicao']
            valor_nominal = row['ValorNominal']

            if not ArquivoAquisicao.objects.filter(cnpj_fundo=self.cnpj_fundo, id_titulo=id_titulo_vx, data_aquisicao=data_aquisicao).exists():
                
                print(f'Uploading {row["IdTituloVx"]}. Acquisition date {row["DataAquisicao"]}. This is line {i} out of {size}. {datetime.now()}')
                
                arquivo_aquisicao = ArquivoAquisicao(
                    cnpj_fundo=self.cnpj_fundo,
                    cedente_cnpj_cpf = cedente_cnpj_cpf,
                    cedente_nome = cedente_nome,
                    sacado_cnpj_cpf = sacado_cnpj_cpf,
                    sacado_nome = sacado_nome,
                    id_titulo = id_titulo_vx,
                    tipo_ativo = tipo_ativo,
                    data_emissao = data_emissao,
                    data_aquisicao = data_aquisicao,
                    data_vencimento = data_vencimento,
                    numero_titulo = numero_titulo,
                    parcela_titulo = numero_parcela,
                    campo_chave = campo_chave,
                    valor_aquisicao = valor_aquisicao,
                    valor_nominal = valor_nominal
                )

                arquivo_aquisicao.save()
            
            else:
                print(f'No data to upload... {datetime.now()}')

class UploadLiquidacao(UploadBase):
    
    def __init__(self, response, cnpj_fundo: str):
        self.response = response 
        self.cnpj_fundo = cnpj_fundo

    def upload_table(self):
        
        i = 0
        size = len(self.response)
        for row in self.response:
            
            i += 1
            # cnpj_fundo = row['cnpjFundo']
            codigo_ocorrencia = row['CodigoOcorrencia']
            ocorrencia = row['Ocorrencia']
            id_titulo = row['IdTituloVx']
            situacao = row['Situacao']
            cedente_cnpj_cpf = row['CedenteCnpjCpf'].replace('.', '').replace('-', '').replace('/', '')
            cedente_nome = row['CedenteNome']
            sacado_cnpj_cpf = row['SacadoCnpjCpf'].replace('.', '').replace('-', '').replace('/', '')
            sacado_nome = row['SacadoNome']
            tipo_ativo = row['TipoAtivo']
            data_vencimento = pd.to_datetime(row['DataVencimento'], format='%d/%m/%Y').strftime('%Y-%m-%d') if row['DataVencimento'] else None
            data_pagamento = pd.to_datetime(row['DataPagamento'], format='%d/%m/%Y').strftime('%Y-%m-%d') if row['DataPagamento'] else None
            numero_titulo = row['NumeroTitulo'].split('-')[0]
            numero_parcela = FormatDataToUpload().format_installments(row['NumeroTitulo'], row['CedenteNome'])
            campo_chave = row['CampoChave']
            valor_nominal = row['ValorNominal']
            valor_pagamento = row['ValorPagamento']
            valor_residual = row['ValorResidual']
            abatimentos = row['Abatimentos']
            juros = row['Juros']
            pagamento_parcial = row['PagamentoParcial']
            status_descricao = row['StatusDescricao']
            data_liquidacao = pd.to_datetime(row['DataLiquidacao'], format='%d/%m/%Y').strftime('%Y-%m-%d') if row['DataLiquidacao'] else None
            valor_presente_abertura = row['ValorPresenteAbertura']
            valor_nominal_abertura = row['ValorNominalAbertura']
            impacto_pagamento = row['ImpactoPagamento']
            id_titulo_vortx_origem_efeito_vagao = row['IdTituloVortxOrigemEfeitoVagao']
            gerador_efeito_vagao = row['GeradorEfeitoVagao']

            if not ArquivoLiquidacao.objects.filter(cnpj_fundo=self.cnpj_fundo, id_titulo=id_titulo, data_pagamento=data_pagamento).exists():
                
                print(f'Uploading {row["IdTituloVx"]}. Liquidation data {row["DataPagamento"]}. This is line {i} out of {size}. {datetime.now()}')    
                
                arquivo_liquidacao = ArquivoLiquidacao(
                    cnpj_fundo=self.cnpj_fundo,
                    codigo_ocorrencia = codigo_ocorrencia,
                    ocorrencia = ocorrencia,
                    id_titulo = id_titulo,
                    situacao = situacao,
                    cedente_cnpj_cpf = cedente_cnpj_cpf,
                    cedente_nome = cedente_nome,
                    sacado_cnpj_cpf = sacado_cnpj_cpf,
                    sacado_nome = sacado_nome,
                    tipo_ativo = tipo_ativo,
                    data_vencimento = data_vencimento,
                    data_pagamento = data_pagamento,
                    numero_titulo = numero_titulo,
                    parcela_titulo = numero_parcela,
                    campo_chave = campo_chave,
                    valor_nominal = valor_nominal,
                    valor_pagamento = valor_pagamento,
                    valor_residual = valor_residual,
                    abatimentos = abatimentos,
                    juros = juros,
                    pagamento_parcial = pagamento_parcial,
                    status_descricao = status_descricao,
                    data_liquidacao = data_liquidacao,
                    valor_presente_abertura = valor_presente_abertura,
                    valor_nominal_abertura = valor_nominal_abertura,
                    impacto_pagamento = impacto_pagamento,
                    id_titulo_vortx_origem_efeito_vagao = id_titulo_vortx_origem_efeito_vagao,
                    gerador_efeito_vagao = gerador_efeito_vagao
                )

                arquivo_liquidacao.save()
            
            else:
                print(f'No data to upload... {datetime.now()}')


class UploadFundoCotas(UploadBase):

    def upload_table(self):

        for _, row in self.df.iterrows():

            carteira = row['carteira']
            cnpj = row['cnpjFundo'].replace('.', '').replace('/', '').replace('-', '').strip()
            date = pd.to_datetime(row['dataAtual'], format=r'%d/%m/%Y').strftime(r"%Y-%m-%d")
            
            if not CotasFundo.objects.filter(data=date, carteira=carteira, cnpj_fundo=cnpj).exists():
                
                # Create a new instance of AssetPrice and save it to the database
                cotas_fundo = CotasFundo(
                    data=date,
                    carteira=carteira,
                    cnpj_fundo=cnpj,
                    nome=row['nome'],
                    administracao=row['administracao'],
                    pl=round(row['pl'], 2),
                    quantidade_cotas=round(row['quantidadeCotas'], 2),
                    valor_cota=round(row['valorCota'], 2),
                    variacao_cota=round(row['variacaoCota'], 2)
                )

                cotas_fundo.save()

class UploadContasPagar(UploadBase):

    def upload_table(self):

       for _, row in self.df.iterrows():

            carteira = row['carteira']
            cnpj = row['cnpjFundo'].replace('.', '').replace('/', '').replace('-', '').strip()
            date = row['data']
            nome = row['nome'].strip()
            despesa = row['despesa'].strip()
            detalhes = row['detalhes'].strip()
            valor = round(row['valor'], 2)

            if not Pagar.objects.filter(data=date, carteira=carteira, cnpj_fundo=cnpj, nome=nome, detalhes=detalhes).exists():
                
                # Create a new instance of AssetPrice and save it to the database
                pagar = Pagar(
                    data=date,
                    carteira=carteira,
                    cnpj_fundo=cnpj,
                    nome=nome,
                    despesa=despesa,
                    detalhes=detalhes,
                    valor=valor
                )

                pagar.save()

class UploadContasReceber(UploadBase):

    def upload_table(self):

        for _, row in self.df.iterrows():

             cnpj = row['cnpjFundo'].replace('.', '').replace('/', '').replace('-', '').strip()
             carteira = row['carteira']
             date = row['data']
             nome = row['nome'].strip()
             val_receber = row['valReceb'].strip()
             detalhes = row['detalhes'].strip()
             valor = round(row['valor'], 2)

             if not Receber.objects.filter(cnpj_fundo=cnpj, carteira=carteira, data=date, nome=nome, valor_receber=val_receber, detalhes=detalhes).exists():
                 
                 receber = Receber(
                    data=date,
                    carteira=carteira,
                    cnpj_fundo=cnpj,
                    nome=nome,
                    detalhes=detalhes,
                    valor_receber=val_receber,
                    valor=valor 
                 )

                 receber.save()

class UploadDisponibilidade(UploadBase):

    def upload_table(self):
        
        for _, row in self.df.iterrows():

            cnpj = row['cnpjFundo'].replace('.', '').replace('/', '').replace('-', '').strip()
            carteira = row['carteira']
            date = row['data']
            nome = row['nome'].strip()
            instituicao = row['instituicao'].strip()
            saldo = round(row['saldo'], 2)

            if not Disponibilidade.objects.filter(cnpj_fundo=cnpj, carteira=carteira, data=date, nome=nome, instituicao=instituicao).exists():

                disponilidade = Disponibilidade(
                    cnpj_fundo=cnpj,
                    carteira=carteira,
                    data=date,
                    nome=nome,
                    instituicao=instituicao,
                    saldo=saldo
                )

                disponilidade.save()

class UploadCotasAplicadas(UploadBase):

    def upload_table(self):

        for _, row in self.df.iterrows():

            cnpj = row['cnpjFundo'].replace('.', '').replace('/', '').replace('-', '').strip()
            carteira = row['carteira']
            date = row['data']
            nome = row['nome'].strip()
            titulo = row['titulo'].strip()
            tipo_fundo = row['tipoFundo']
            fundo = row['fundo']
            cnpj_terceiro = row['cnpj'].strip()
            quantidade = round(row['quantidade'], 2)
            valor_cota = round(row['valorCota'], 2)
            valor_bruto = round(row['valorBruto'], 2)
            tributos = round(row['tributos'], 2)
            valor_liquido = round(row['valorLiquido'], 2)

            if not CotasAplicadas.objects.filter(cnpj_fundo=cnpj, carteira=carteira, data=date, nome=nome, titulo=titulo, tipo_fundo=tipo_fundo, fundo=fundo, cnpj_terceiro=cnpj_terceiro).exists():

                cotas_aplicadas = CotasAplicadas(
                    cnpj_fundo=cnpj,
                    carteira=carteira,
                    data=date,
                    nome=nome,
                    titulo=titulo,
                    tipo_fundo=tipo_fundo,
                    fundo=fundo,
                    cnpj_terceiro=cnpj_terceiro,
                    quantidade=quantidade,
                    valor_cota=valor_cota,
                    valor_bruto=valor_bruto,
                    tributos=tributos,
                    valor_liquido=valor_liquido
                )

                cotas_aplicadas.save()

class UploadCompromissada(UploadBase):

    def upload_table(self):

        for _, row in self.df.iterrows():

            cnpj_fundo = row['cnpjFundo'].replace('.', '').replace('/', '').replace('-', '').strip()
            carteira = row['carteira']
            tipo = row['tipo'].strip()
            nome = row['nome'].strip()
            nome_mercado = row['nomeMercado'].strip()
            codigo_custodia = row['codigoCustodia']
            emissor = row['emissor']
            
            try:
                data_compra = pd.to_datetime(row['dataCompra'], format=r'%d/%m/%Y').strftime(r'%Y-%m-%d')
            except:
                data_compra = None

            data_retorno_compromissada = pd.to_datetime(row['dataRetornoCompromissada'], format=r'%d/%m/%Y').strftime(r'%Y-%m-%d')
            data_emissao_lastro = pd.to_datetime(row['dataEmissaoLastro'], format=r'%d/%m/%Y').strftime(r'%Y-%m-%d')
            data_vencimento_lastro = pd.to_datetime(row['dataVencimentoLastro'], format=r'%d/%m/%Y').strftime(r'%Y-%m-%d')
            data = row['data']
            taxa = round(float(str(row['taxa']).replace(',', '.')), 2)
            indexador = row['indexador']
            quantidade = row['quantidade']
            valor_compra = round(float(str(row['valorCompra']).replace(',', '.')), 2)
            valor_retorno_pre = round(float(str(row['valorRetornoPre']).replace(',', '.')), 2)
            mercado_atual = round(float(str(row['mercadoAtual']).replace(',', '.')), 2)

            if not Compromissada.objects.filter(cnpj_fundo=cnpj_fundo, tipo=tipo, carteira=carteira, nome_mercado=nome_mercado, codigo_custodia=codigo_custodia, quantidade=quantidade, valor_compra=valor_compra):

                compromissada = Compromissada(
                    cnpj_fundo=cnpj_fundo,
                    carteira=carteira,
                    nome=nome,
                    tipo=tipo,
                    nome_mercado=nome_mercado,
                    codigo_custodia=codigo_custodia,
                    emissor=emissor,
                    data_compra=data_compra,
                    data_retorno_compromissada=data_retorno_compromissada,
                    data_emissao_lastro=data_emissao_lastro,
                    data_vencimento_lastro=data_vencimento_lastro,
                    taxa=taxa,
                    indexador=indexador,
                    quantidade=quantidade,
                    valor_compra=valor_compra,
                    valor_retorno_pre=valor_retorno_pre,
                    mercado_atual=mercado_atual,
                    data=data
                )

                compromissada.save()

class UploadExtratoBanco(UploadBase):
    
    def upload_table(self):


        for col in ['debito', 'credito', 'saldoInicial', 'saldoFinal']:
        
            self.df[col] = self.df[col].astype(float)
            self.df[col] = self.df[col].round(4)

        print('Adding information to ExtratoBanco...')
        for _, row in self.df.iterrows():

            documento = row['documento'].strip()
            cnpj = row['cnpj_fundo'].strip().replace('.', '').replace('/', '').replace('-', '').strip()
            date = pd.to_datetime(row['dataPosicao']).strftime(r"%Y-%m-%d")

            if not ExtratoBanco.objects.filter(data=date, documento=documento, cnpj_fundo=cnpj).exists():
                
                # Create a new instance of AssetPrice and save it to the database
                bank_extract = ExtratoBanco(
                    data=date,
                    documento=documento,
                    cnpj_fundo=cnpj,
                    saldo_inicial=row['saldoInicial'],
                    saldo_final=row['saldoFinal'],
                    debito=row['debito'],
                    credito=row['credito'],
                    descricao=row['descricao'].strip(),
                    detalhes=row['detalhes'],
                    tipo=row['tipo'],
                    banco_contraparte=row['banco'],
                    agencia_contraparte=row['agencia'],
                    conta_contraparte=row['conta']
                )

                bank_extract.save()
    
class UploadBancoFundo(UploadBase):

    def upload_table(self):
        print('Adding information to BancoFundo...')
        for _, row in self.df.iterrows():
        
            banco = row['banco']
            conta = row['conta']
            digito = row['digito']
            agencia = row['agencia']
            cnpj_fundo = row['cnpj_fundo'].replace('.', '').replace('/', '').replace('-', '').strip()

            if not BancoFundo.objects.filter(banco=banco, conta=conta, digito=digito, agencia=agencia).exists():
                
                bank_fund = BancoFundo(
                        cnpj_fundo=cnpj_fundo,
                        banco=banco,
                        conta=conta,
                        digito=digito,
                        agencia=agencia
                    )

                bank_fund.save()