from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.authtoken.models import Token
from rest_framework.parsers import MultiPartParser, FormParser
from django.contrib.auth import authenticate
from django.http import HttpResponse
import csv
from io import StringIO
import pandas as pd

from .models import (
    AquisicaoManual,
    LiquidacaoManual,
    EstoqueManual,
    Fundos,
)
from .views import UploadMovimentationsView
from .xlsx_csv_files_handler import download_data_from_table

def download_template(request):
    table_type = request.GET.get("table_type")

    if table_type not in ["Aquisicao", "Liquidacao"]:
        return HttpResponse("Tipo inválido", status=400)

    templates = {
        "Aquisicao": [
            "sacado_cnpj_cpf", "sacado_nome", "id_titulo_custod", "data_aquisicao",
            "data_vencimento", "numero_titulo", "campo_chave", "valor_aquisicao",
            "valor_nominal", "cnpj_fundo"
    ],
        "Liquidacao": [
            "id_zefra", "cnpj_fundo", "movimento", "campo_chave", "numero_titulo", "id_titulo_custod",
            "cpfcnpj_sacado", "tipo_baixa", "valor_nominal_baixa", "valor_pagamento",
            "valor_desconto", "valor_tarifa", "data_baixa_custod", "data_pagamento"
        ]
    }

    columns = templates[table_type]

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(columns)

    response = HttpResponse(output.getvalue(), content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename=template_{table_type.lower()}.csv'
    return response

class APILoginView(APIView):
    authentication_classes = []
    permission_classes = []

    def options(self, request, *args, **kwargs):
        response = Response()
        response['Access-Control-Allow-Origin'] = 'https://app.zefrahub.com'
        response['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        response['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
        response['Access-Control-Allow-Credentials'] = 'true'
        return response

    def post(self, request, *args, **kwargs):
        username = request.data.get("username")
        password = request.data.get("password")
        user = authenticate(username=username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return Response({"token": token.key})
        return Response(
            {"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED
        )


class UploadMovimentationsAPI(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, *args, **kwargs):
        table_type = request.data.get("table_type")
        csv_file = request.FILES.get("csv_file")
        if not table_type or not csv_file:
            return Response(
                {"detail": "table_type and csv_file are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        chunk = pd.read_csv(csv_file, sep=";", chunksize=5000)
        model_map = {
            "Aquisicao": AquisicaoManual,
            "Liquidacao": LiquidacaoManual,
        }
        model = model_map.get(table_type)
        if model is None:
            return Response(
                {"detail": "Invalid table_type"}, status=status.HTTP_400_BAD_REQUEST
            )

        helper = UploadMovimentationsView()
        to_insert, dup_df = helper.classify_upload_duplicate_rows(
            chunk, table_type, model
        )
        objs = [model(**row.to_dict()) for row in to_insert]
        model.objects.bulk_create(objs)

        if len(dup_df) > 0:
            csv_buffer = dup_df.to_csv(index=False)
            response = HttpResponse(csv_buffer, content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="duplicados.csv"'
            return response

        return Response({"inserted": len(to_insert)})


class DownloadMovimentationsAPI(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        tables = request.query_params.getlist("tables")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        fundo = request.query_params.get("fundo")

        fundos_dict = {f.nome_abreviado: f.cnpj_fundo for f in Fundos.objects.all()}
        cnpj_fundo = fundos_dict.get(fundo)

        table_date_map = {
            "ArquivoAquisicao": (AquisicaoManual, "data_aquisicao"),
            "ArquivoLiquidacao": (LiquidacaoManual, "data_baixa_custod"),
            "ArquivoEstoque": (EstoqueManual, "data_estoque"),
        }

        return download_data_from_table(
            tables,
            table_date_map,
            start_date,
            end_date,
            cnpj_fundo,
            fundo,
            file_type="csv",
        )

class DownloadEstoqueAPI(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        fundo = request.query_params.get("fundo")
        data = request.query_params.get("data")
        if not fundo or not data:
            return Response(
                {"detail": "fundo and data are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        fundos_dict = {f.nome_abreviado: f.cnpj_fundo for f in Fundos.objects.all()}
        cnpj_fundo = fundos_dict.get(fundo)

        table_date_map = {
            "ArquivoEstoque": (EstoqueManual, "data_estoque"),
        }
        return download_data_from_table(
            [
                "ArquivoEstoque",
            ],
            table_date_map,
            data,
            data,
            cnpj_fundo,
            fundo,
            file_type="csv",
        )
    
class FundosListAPI(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        fundos = Fundos.objects.all().values_list("nome_abreviado", flat=True)
        return Response(list(fundos))
    
class PreviewMovimentationUpload(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        table_type = request.data.get("table_type")
        csv_file = request.FILES.get("csv_file")
        if not table_type or not csv_file:
            return Response({"detail": "Faltam campos"}, status=400)

        df = pd.read_csv(csv_file, sep=";")

        if "cnpj_fundo" not in df.columns or "valor_aquisicao" not in df.columns or "campo_chave" not in df.columns:
            return Response({"detail": "Campos obrigatórios ausentes no CSV."}, status=400)

        resumo = (
            df.groupby("cnpj_fundo")
            .agg(valor_total=('valor_aquisicao', 'sum'), total_chaves=('campo_chave', 'nunique'))
            .reset_index()
            .to_dict(orient='records')
        )

        pending = PendingUpload.objects.create(
            user=request.user,
            table_type=table_type,
            raw_data=df.to_dict(orient='records'),
            summary=resumo,
        )

        return Response({"summary": resumo, "upload_id": str(pending.upload_id), "table_type": table_type})

class ConfirmUploadMovimentation(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        upload_id = request.data.get("upload_id")
        try:
            pending = PendingUpload.objects.get(upload_id=upload_id, user=request.user, confirmed=False)
        except PendingUpload.DoesNotExist:
            return Response({"detail": "Upload não encontrado"}, status=404)

        model_map = {
            "Aquisicao": AquisicaoManual,
            "Liquidacao": LiquidacaoManual,
        }
        model = model_map.get(pending.table_type)
        if not model:
            return Response({"detail": "Tipo de tabela inválido"}, status=400)

        objs = [model(**row, upload_id=pending.upload_id) for row in pending.raw_data]
        model.objects.bulk_create(objs)
        pending.confirmed = True
        pending.save()

        return Response({"inserted": len(objs), "table_type": pending.table_type, "upload_id": str(pending.upload_id)})

class ListPendingUploads(APIView):
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        pendings = PendingUpload.objects.filter(user=request.user, confirmed=False)
        data = [
            {
                "upload_id": str(p.upload_id),
                "created_at": p.created_at,
                "summary": p.summary,
                "table_type": p.table_type,
            }
            for p in pendings
        ]
        return Response(data)
