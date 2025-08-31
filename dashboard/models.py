from django.db import models
from django.contrib.postgres.fields import ArrayField
from django.contrib.auth.models import User
import uuid

# Create your models here.

class UserExtended(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_users', null=True, blank=True)

    class Meta:
        db_table = 'user_extended'

class RemessaMeta(models.Model):
    """
    Guarda o resumo de cada remessa.
    """
    STATUS_CHOICES = [
        ('processando', 'Processando'),
        ('aguardando_aprovacao', 'Aguardando Aprovação'),
        ('erro_identificado', 'Erro'),
        ('concluido', 'Concluído'),
        ('reprovado', 'Reprovado'),
    ]

    remessa_id = models.CharField(max_length=64, primary_key=True)
    cnpj_fundo = models.CharField(max_length=20)
    data_baixa_custod = models.DateField()
    tipo_arquivo = models.CharField(max_length=50)
    cnpj_cedente = models.CharField(max_length=20)
    total_linhas = models.PositiveIntegerField()
    total_valor = models.DecimalField(max_digits=18, decimal_places=2)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='processando')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    aprovado_por = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    aprovado_em = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.remessa_id

class RemessaItem(models.Model):
    """
    Guarda cada linha do arquivo, associada a um remessa_id.
    """
    remessa = models.ForeignKey(RemessaMeta, related_name='items', on_delete=models.CASCADE)
    line_fingerprint = models.CharField(max_length=128, unique=True)
    campo_chave = models.CharField(max_length=128)
    # Campos do seu arquivo – ajuste conforme seus dados
    cnpj_fundo = models.CharField(max_length=20)
    cnpj_cedente = models.CharField(max_length=20)
    data_baixa_custod = models.DateField()
    numero_titulo = models.CharField(max_length=50)
    valor_nominal = models.DecimalField(max_digits=18, decimal_places=2)
    tipo_arquivo = models.CharField(max_length=50)
    status_item = models.CharField(max_length=30, default='rascunho')
    migrado = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['remessa', 'line_fingerprint']),
        ]

    def __str__(self):
        return f'{self.remessa.remessa_id} - {self.campo_chave}'
    
class FundInfo(models.Model):

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    cnpj_fundo = models.CharField(max_length=20)
    nome_fundo = models.CharField(max_length=20, null=True)
    administradora = models.CharField(max_length=200)
    data_inicio_operacao = models.DateField()
    data_fim_operacao = models.DateField(null=True, blank=True)
    data_registro = models.DateTimeField(auto_now_add=True)
    token = models.CharField(max_length=50)
    login = models.CharField(max_length=20)
    handshake = models.CharField(max_length=20, null=True)

    class Meta:
        db_table = 'fundos_info'
        app_label = 'dashboard'
        unique_together = (('cnpj_fundo'), )

    def __str__(self):
        return self.cnpj_fundo + '_' + self.data_registro.strftime(r"%Y-%m-%d")

class CotasFundo(models.Model):
    
    carteira = models.CharField(max_length=10)
    cnpj_fundo = models.CharField(max_length=25)
    nome = models.CharField(max_length=25)
    data = models.DateField()
    administracao = models.CharField(max_length=100)
    pl = models.DecimalField(max_digits=30, decimal_places=4)
    quantidade_cotas = models.DecimalField(max_digits=100, decimal_places=4)
    valor_cota = models.DecimalField(max_digits=100, decimal_places=4)
    variacao_cota = models.DecimalField(max_digits=100, decimal_places=4)

    class Meta:
        db_table = 'cotas_fundos'
        app_label = 'dashboard'
        unique_together = (('carteira', 'cnpj_fundo', 'data'), )

    def __str__(self):
        return self.carteira + "_" + self.cnpj_fundo + '_' + self.data.strftime(r"%Y-%m-%d")
    
class ExtratoBanco(models.Model):

    cnpj_fundo = models.CharField(max_length=100)
    debito = models.DecimalField(max_digits=100, decimal_places=4)
    credito = models.DecimalField(max_digits=100, decimal_places=4)
    saldo_inicial = models.DecimalField(max_digits=100, decimal_places=4)
    saldo_final = models.DecimalField(max_digits=100, decimal_places=4)
    data = models.DateField()
    descricao = models.CharField(max_length=500)
    detalhes = models.CharField(max_length=500, null=True)
    tipo = models.CharField(max_length=200, null=True)
    documento = models.CharField(max_length=200)
    banco_contraparte = models.CharField(max_length=100, null=True)
    agencia_contraparte = models.CharField(max_length=100, null=True)
    conta_contraparte = models.CharField(max_length=100, null=True)

    class Meta:
        db_table = 'extrato_banco'
        app_label = 'dashboard'
        unique_together = (('cnpj_fundo', 'data', 'documento'), )

    def __str__(self):
        return self.cnpj_fundo + "_" + self.documento + '_' + self.data.strftime(r"%Y-%m-%d")
    
class BancoFundo(models.Model):

    cnpj_fundo = models.CharField(max_length=25)
    banco = models.CharField(max_length=100, null=True)
    conta = models.CharField(max_length=100, null=True)
    digito = models.CharField(max_length=10, null=True)
    agencia = models.CharField(max_length=100, null=True)

    class Meta:
        db_table = 'banco_fundo'
        app_label = 'dashboard'
        unique_together = (('cnpj_fundo', 'banco', 'conta', 'digito', 'agencia'), )

class Pagar(models.Model):

    data = models.DateField(null=True)
    cnpj_fundo = models.CharField(max_length=100)
    carteira = models.CharField(max_length=100) 
    nome = models.CharField(max_length=100)
    despesa = models.CharField(max_length=100, null=True)
    detalhes = models.CharField(max_length=100)
    valor = models.DecimalField(max_digits=100, decimal_places=4)

    class Meta:
        db_table = 'contas_pagar'
        app_label = 'dashboard'

class Receber(models.Model):

    data = models.DateField(null=True)
    cnpj_fundo = models.CharField(max_length=100)
    carteira = models.CharField(max_length=100)
    nome = models.CharField(max_length=100)
    valor_receber = models.CharField(max_length=100, null=True)
    detalhes = models.CharField(max_length=100)
    valor = models.DecimalField(max_digits=100, decimal_places=4)

    class Meta:
        db_table = 'contas_receber'
        app_label = 'dashboard'

class Disponibilidade(models.Model):

    data = models.DateField(null=True)
    cnpj_fundo = models.CharField(max_length=100)
    carteira = models.CharField(max_length=100)
    nome = models.CharField(max_length=100)
    instituicao = models.CharField(max_length=100)
    saldo = models.DecimalField(max_digits=20, decimal_places=4)

    class Meta:
        db_table = 'disponibilidade'
        app_label = 'dashboard'

class CotasAplicadas(models.Model):

    data = models.DateField(null=True)
    cnpj_fundo = models.CharField(max_length=100)
    carteira = models.CharField(max_length=100)
    nome = models.CharField(max_length=100) 
    titulo = models.CharField(max_length=100)
    tipo_fundo = models.CharField(max_length=100)
    fundo = models.CharField(max_length=100)
    cnpj_terceiro = models.CharField(max_length=100)
    quantidade = models.DecimalField(max_digits=20, decimal_places=4)
    valor_cota = models.DecimalField(max_digits=20, decimal_places=4)
    valor_bruto = models.DecimalField(max_digits=20, decimal_places=4)
    tributos = models.DecimalField(max_digits=20, decimal_places=4)
    valor_liquido = models.DecimalField(max_digits=20, decimal_places=4)

    class Meta:
        db_table = 'cotas_aplicadas'
        app_label = 'dashboard'

class Compromissada(models.Model):

    cnpj_fundo = models.CharField(max_length=100)
    carteira = models.CharField(max_length=100)
    nome = models.CharField(max_length=100)
    nome_mercado = models.CharField(max_length=100)
    tipo = models.CharField(max_length=100)
    codigo_custodia = models.CharField(max_length=100)
    emissor = models.CharField(max_length=100)
    data_compra = models.DateField(null=True)
    data_retorno_compromissada = models.DateField()
    data_emissao_lastro = models.DateField()
    data_vencimento_lastro = models.DateField()
    data = models.DateField(null=True)
    taxa = models.DecimalField(max_digits=20, decimal_places=4)
    indexador = models.CharField(max_length=100)
    quantidade = models.IntegerField()
    valor_compra = models.DecimalField(max_digits=20, decimal_places=4)
    valor_retorno_pre = models.DecimalField(max_digits=20, decimal_places=4)
    mercado_atual = models.DecimalField(max_digits=20, decimal_places=4)

    class Meta:
        db_table = 'compromissada'
        app_label = 'dashboard'

class CnabRules(models.Model):

    layout = models.CharField(max_length=100)
    header_rules = models.BinaryField()
    body_rules = models.BinaryField()
    trailler_rules = models.BinaryField()

    class Meta:
        db_table = 'cnab_rules'
        app_label = 'dashboard'

class XmlConversor(models.Model):

    nome = models.CharField(max_length=100, null=True)
    administradora = models.CharField(max_length=100, null=True)
    template = ArrayField(base_field=models.TextField(), size=None, null=True)
    tipo = models.CharField(max_length=100, null=True)

    class Meta:
        db_table = 'xml_conversor'
        app_label = 'dashboard'

class UserEvents(models.Model):
    user = models.CharField(max_length=255)
    date = models.DateTimeField(auto_now_add=True)
    functionality = models.CharField(max_length=255)
    module = models.CharField(max_length=255)
    metadata = models.JSONField(null=True, blank=True)  
    
    def __str__(self):
        return f"{self.user.username} - {self.functionality} - {self.date}"

    class Meta:
        db_table = 'user_events'
        ordering = ['-date']

class CotistasInfo(models.Model):

    cnpj_fundo = models.CharField(max_length=20)
    data_registro = models.DateTimeField(auto_now_add=True) 
    nome = models.CharField(max_length=100, null=True)
    carteira = models.CharField(max_length=10)
    tipo_cotista = models.CharField(max_length=20) 

    class Meta:
        db_table = 'cotistas_info'

class ArquivoLiquidacao(models.Model):

    cnpj_fundo = models.CharField(max_length=50, null=True)
    codigo_ocorrencia = models.IntegerField()
    ocorrencia = models.CharField(max_length=255)
    id_titulo = models.CharField(max_length=50)
    situacao = models.CharField(max_length=100)
    cedente_cnpj_cpf = models.CharField(max_length=50)
    cedente_nome = models.CharField(max_length=255)
    sacado_cnpj_cpf = models.CharField(max_length=50)
    sacado_nome = models.CharField(max_length=255)
    tipo_ativo = models.CharField(max_length=50)
    data_vencimento = models.DateField(null=True)
    data_pagamento = models.DateField(null=True)
    numero_titulo = models.CharField(max_length=255)
    parcela_titulo = models.CharField(max_length=50)
    campo_chave = models.CharField(max_length=255)
    valor_nominal = models.DecimalField(max_digits=50, decimal_places=2)
    valor_pagamento = models.DecimalField(max_digits=50, decimal_places=2)
    valor_residual = models.DecimalField(max_digits=50, decimal_places=2)
    abatimentos = models.DecimalField(max_digits=50, decimal_places=2)
    juros = models.DecimalField(max_digits=50, decimal_places=5)
    pagamento_parcial = models.CharField(max_length=5) 
    status_descricao = models.CharField(max_length=255)
    data_liquidacao = models.DateField(null=True)
    valor_presente_abertura = models.DecimalField(max_digits=50, decimal_places=2)
    valor_nominal_abertura = models.DecimalField(max_digits=50, decimal_places=2)
    impacto_pagamento = models.DecimalField(max_digits=50, decimal_places=2, null=True)
    id_titulo_vortx_origem_efeito_vagao = models.CharField(max_length=50)
    gerador_efeito_vagao = models.CharField(max_length=10)  # Assuming 'SIM' or 'NAO'

    def __str__(self):
        return f"{self.tipo_ativo} - {self.numero_titulo} - {self.parcela_titulo}"
    
    class Meta:
        db_table = 'liquidacao'

class ArquivoAquisicao(models.Model):

    cnpj_fundo = models.CharField(max_length=50, null=True)
    tipo = models.CharField(max_length=5)
    cedente_cnpj_cpf = models.CharField(max_length=25)
    cedente_nome = models.CharField(max_length=255)
    sacado_cnpj_cpf = models.CharField(max_length=25)
    sacado_nome = models.CharField(max_length=255)
    id_titulo = models.CharField(max_length=50)
    tipo_ativo = models.CharField(max_length=50)
    data_emissao = models.DateField(null=True)
    data_aquisicao = models.DateField(null=True)
    data_vencimento = models.DateField(null=True)
    numero_titulo = models.CharField(max_length=255)
    parcela_titulo = models.CharField(max_length=50)
    campo_chave = models.CharField(max_length=255)
    valor_aquisicao = models.DecimalField(max_digits=50, decimal_places=2)
    valor_nominal = models.DecimalField(max_digits=50, decimal_places=2)
    fonte_dados = models.CharField(max_length=50, default='api')
    nome_fonte_dados = models.CharField(max_length=50, default='vortx')

    def __str__(self):
        return f"{self.tipo} - {self.numero_titulo} - {self.parcela_titulo}"
    
    class Meta:
        db_table = 'aquisicao'
        
class RegistrationToken(models.Model):
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    is_used = models.BooleanField(default=False)
    
class AquisicaoManual(models.Model):
    
    cnpj_fundo = models.CharField(max_length=50, null=True)
    sacado_cnpj_cpf = models.CharField(max_length=50)
    sacado_nome = models.CharField(max_length=255)
    id_titulo = models.CharField(max_length=50)
    data_aquisicao = models.DateField()
    data_vencimento = models.DateField()
    numero_titulo = models.CharField(max_length=255)
    campo_chave = models.CharField(max_length=255)
    valor_aquisicao = models.DecimalField(max_digits=50, decimal_places=2)
    valor_nominal_original = models.DecimalField(max_digits=50, decimal_places=2)
    data_upload = models.DateField(auto_now_add=True, null=True)
    upload_id = models.UUIDField(null=True, db_index=True)
    
    class Meta:
        db_table = 'aquisicao_manual'
        
class LiquidacaoManual(models.Model):
    
    cnpj_fundo = models.CharField(max_length=50, null=True)
    movimento = models.CharField(max_length=50, null=True)
    campo_chave = models.CharField(max_length=255, null=True)
    numero_titulo = models.CharField(max_length=255, null=True)
    id_titulo_custodiante = models.CharField(max_length=50, null=True)
    cpfcnpj_sacado = models.CharField(max_length=50, null=True)
    tipo_baixo = models.CharField(max_length=50, null=True)
    valor_nominal_baixa = models.DecimalField(max_digits=50, decimal_places=2, null=True)
    valor_pagamento = models.DecimalField(max_digits=50, decimal_places=2, null=True)
    valor_desconto = models.DecimalField(max_digits=50, decimal_places=2, null=True)
    valor_tarifa = models.DecimalField(max_digits=50, decimal_places=2, null=True)
    data_pagamento = models.DateField(null=True)
    data_baixa_custod = models.DateField(null=True)
    data_upload = models.DateField(auto_now_add=True, null=True)
    upload_id = models.UUIDField(null=True, db_index=True)
    
    class Meta:
        db_table = 'liquidacao_manual'
        
class EstoqueManual(models.Model):
    
    campo_chave = models.CharField(max_length=255)
    cnpj_fundo = models.CharField(max_length=50, null=True)
    data_estoque = models.DateField()
    data_aquisicao = models.DateField()
    data_vencimento = models.DateField()
    valor_aquisicao = models.DecimalField(max_digits=50, decimal_places=2)
    valor_nominal_original = models.DecimalField(max_digits=50, decimal_places=2)
    valor_nominal_baixa = models.DecimalField(max_digits=50, decimal_places=2)
    valor_nominal_atual = models.DecimalField(max_digits=50, decimal_places=2)
    value_ratio_today = models.DecimalField(max_digits=50, decimal_places=2)
    prazo_aquisicao = models.IntegerField()
    prazo_parcela = models.IntegerField()
    valor_presente = models.DecimalField(max_digits=50, decimal_places=2)
    
    class Meta:
        db_table = 'estoque_manual'
        # indexes = [
        #     models.Index(fields=['campo_chave', 'data_estoque']),
        # ]

class BusinessDays(models.Model):
    data = models.DateField(unique=True)
    tipo = models.CharField(max_length=50)

    class Meta:
        ordering = ['data']
        db_table = 'business_days'


class Feriado(models.Model):
    data = models.DateField(unique=True)
    descricao = models.CharField(max_length=255)
    tipo = models.CharField(max_length=50)

    class Meta:
        verbose_name = "Feriado"
        verbose_name_plural = "Feriados"
        ordering = ['data']
        
        db_table = 'feriado'

    def __str__(self):
        return f"{self.data} - {self.descricao} ({self.tipo})"     

class DiasUteis(models.Model):
    data_inicio = models.DateField()
    data_fim = models.DateField()
    dias_uteis = models.IntegerField()

    class Meta:
        verbose_name = "Quantidade de dias úteis entre datas"
        db_table = 'dias_uteis'

class Fundos(models.Model):
    cnpj_fundo = models.CharField(max_length=50)
    nome_fundo = models.CharField(max_length=255)
    nome_abreviado = models.CharField(max_length=255)

    class Meta:
        
        db_table = 'fundos'

    def __str__(self):
        return f"{self.data} - {self.descricao} ({self.tipo})"         
    
class EstoqueFundoAgregagado(models.Model):
    
    cnpj_fundo = models.CharField(max_length=50)
    data_estoque = models.DateField()
    valor_nominal_atual = models.DecimalField(max_digits=50, decimal_places=2)
    valor_presente = models.DecimalField(max_digits=50, decimal_places=2)
    valor_em_atraso = models.DecimalField(max_digits=50, decimal_places=2)
    pdd = models.DecimalField(max_digits=50, decimal_places=2)
    quantidade_contratos = models.IntegerField(null=True)
    
    class Meta:
        
        db_table = 'estoque_agregado_fundos'
    
class PendingUpload(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    upload_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)  # ID visível ao usuário
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    table_type = models.CharField(max_length=50)
    raw_data = models.JSONField()
    summary = models.JSONField()
    confirmed = models.BooleanField(default=False)