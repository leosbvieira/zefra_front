import csv
from io import StringIO
from django.core.management.base import BaseCommand
from dashboard.models import Fundos

DATA = """47.117.773/0001-16,SOLIS CONSIGNADO FEDERAL FUNDO DE INVESTIMENTO EM DIREITOS CREDITORIOS,FIDC Capri
47.117.579/0001-30,CRÉDITO CORPORATIVO SOLIS ITER FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS,FIDC Crédito Corporativo
38.315.137/0001-08,FIDC ESTRUTURADO ZIG,FIDC Zig
57.651.404/0001-62,APPIA FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS RESPONSABILIDADE LIMITADA,FIDC Appia
34.508.357/0001-05,FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS IRON CAPITAL - MEUCASHCARD,FIDC IC MCC
33.827.314/0001-11,BUDAPESTE FUNDO DE INVESTIMENTO MULTIMERCADO CREDITO PRIVADO INVESTIMENTO NO EXTERIOR,FIM Budapeste
46.082.809/0001-00,SOLIS ITER CONSIGNADOS FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS,FIDC Solis ITER Consignados
47.117.821/0001-76,B33 FUNDO DE INVESTIMENTO EM DIREITOS CREDITORIOS NÃO PADRONIZADOS,FIDC B33
38.305.947/0001-83,ESTRUTURADO FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS,FIDC Estruturado
47.117.855/0001-60,FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS SOL CONSIG,FIDC Sol Consig
55.581.400/0001-20,INSS SOLIS ITER FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS,FIDC INSS
47.117.716/0001-37,MCC FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS - RESPONSABILIDADE LIMITADA,FIDC MCC
54.990.152/0001-08,FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS K8 CONSIGNADOS - RESPONSABILIDADE LIMITADA,FIDC K8
54.229.771/0001-84,CAMPANA FUNDO DE INVESTIMENTO EM DIREITOS CREDITÓRIOS,FIDC Campana
59.927.305/0001-96,VGR CONSIGNADO FIDC RL,FIDC VGR"""

class Command(BaseCommand):
    help = 'Importa fundos estáticos para o modelo Fundo'

    def handle(self, *args, **options):
        reader = DATA.split('\n')
        created = 0
        for row in reader:
            cnpj_fundo, nome_fundo, nome_abreviado = row.split(',')
            print(cnpj_fundo)
            print(nome_fundo)
            print(nome_abreviado)
            
            obj, is_created = Fundos.objects.update_or_create(
                cnpj_fundo=cnpj_fundo,
                defaults={
                    'nome_fundo': nome_fundo,
                    'nome_abreviado': nome_abreviado,
                }
            )
            created += 1 if is_created else 0

        self.stdout.write(self.style.SUCCESS(f'{created} fundos importados/criados com sucesso.'))
