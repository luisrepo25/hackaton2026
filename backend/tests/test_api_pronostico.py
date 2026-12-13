"""CU-03: resumen del ultimo pronostico diario en S3 (GET /api/pronostico/ultimo). S3 siempre simulado."""

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError
from django.test import override_settings
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def _s3(objetos, cuerpo=None):
    s3 = MagicMock()
    s3.get_paginator.return_value.paginate.return_value = [{"Contents": objetos}]
    s3.get_object.return_value = {"Body": MagicMock(read=lambda: json.dumps(cuerpo or {}).encode())}
    return s3


def _obj(clave):
    return {"Key": clave, "LastModified": datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)}


@override_settings(S3_BUCKET="bucket-prueba")
def test_devuelve_resumen_del_archivo_mas_reciente(api):
    cuerpo = {
        "fecha_variables": "2024-09-30",
        "endpoint": "alerta-chaqueo-riesgo",
        "predicciones": [{"probabilidad": 0.9}, {"probabilidad": 0.1}, {"probabilidad": 0.6}],
    }
    s3 = _s3([_obj("pronosticos/2024-09-14.json"), _obj("pronosticos/2024-09-30.json")], cuerpo)
    with patch("apps.riesgo.pronostico.boto3.client", return_value=s3):
        resp = api.get("/api/pronostico/ultimo")
    assert resp.status_code == 200
    datos = resp.json()
    assert datos["fecha_variables"] == "2024-09-30"
    assert datos["municipios"] == 3
    assert datos["con_probabilidad_alta"] == 2
    assert datos["generado_en"].startswith("2026-12-13T06:00")  # 10:00 UTC = 06:00 en La Paz
    assert s3.get_object.call_args.kwargs["Key"] == "pronosticos/2024-09-30.json"


@override_settings(S3_BUCKET="bucket-prueba")
def test_sin_archivos_devuelve_404(api):
    with patch("apps.riesgo.pronostico.boto3.client", return_value=_s3([])):
        resp = api.get("/api/pronostico/ultimo")
    assert resp.status_code == 404
    assert resp.json()["error"]["codigo"] == "sin_datos"


@override_settings(S3_BUCKET="bucket-prueba")
def test_si_s3_falla_responde_503_amable(api):
    s3 = MagicMock()
    s3.get_paginator.return_value.paginate.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "x"}}, "ListObjectsV2"
    )
    with patch("apps.riesgo.pronostico.boto3.client", return_value=s3):
        resp = api.get("/api/pronostico/ultimo")
    assert resp.status_code == 503
    assert resp.json()["error"]["codigo"] == "pronostico_no_disponible"


@override_settings(S3_BUCKET="")
def test_sin_bucket_configurado_devuelve_404(api):
    assert api.get("/api/pronostico/ultimo").status_code == 404
