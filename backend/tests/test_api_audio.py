"""CU-12: audio con Amazon Polly (GET /api/municipios/{id}/audio). Polly siempre simulado."""

from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError
from rest_framework.test import APIClient

from tests import datos

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def escenario():
    alfa, _beta, ejecucion = datos.crear_base()
    datos.crear_prediccion(alfa, ejecucion, "2024-09-10", 0.80)
    return alfa


def _polly(audio=b"MP3FALSO"):
    cliente = MagicMock()
    cliente.synthesize_speech.return_value = {"AudioStream": MagicMock(read=lambda: audio)}
    return cliente


def test_devuelve_mp3_con_el_texto_de_la_recomendacion(api, escenario):
    cliente = _polly()
    with patch("apps.riesgo.audio.boto3.client", return_value=cliente):
        resp = api.get(f"/api/municipios/{escenario}/audio?fecha=2024-09-10&perfil=productor")
    assert resp.status_code == 200
    assert resp["Content-Type"] == "audio/mpeg"
    assert resp.content == b"MP3FALSO"
    texto = cliente.synthesize_speech.call_args.kwargs["Text"]
    assert "Riesgo" in texto
    assert cliente.synthesize_speech.call_args.kwargs["OutputFormat"] == "mp3"


def test_segunda_llamada_usa_cache_y_no_vuelve_a_polly(api, escenario):
    cliente = _polly()
    with patch("apps.riesgo.audio.boto3.client", return_value=cliente):
        api.get(f"/api/municipios/{escenario}/audio?fecha=2024-09-10")
        api.get(f"/api/municipios/{escenario}/audio?fecha=2024-09-10")
    assert cliente.synthesize_speech.call_count == 1


def test_sin_datos_devuelve_404(api, escenario):
    resp = api.get(f"/api/municipios/{escenario}/audio?fecha=2020-01-01")
    assert resp.status_code in (404,)


def test_municipio_inexistente_devuelve_404(api, escenario):
    resp = api.get("/api/municipios/99999/audio?fecha=2024-09-10")
    assert resp.status_code == 404
    assert resp.json()["error"]["codigo"] == "no_encontrado"


def test_perfil_invalido_devuelve_400(api, escenario):
    resp = api.get(f"/api/municipios/{escenario}/audio?fecha=2024-09-10&perfil=otro")
    assert resp.status_code == 400


def test_si_polly_falla_responde_503_amable(api, escenario):
    cliente = MagicMock()
    cliente.synthesize_speech.side_effect = ClientError(
        {"Error": {"Code": "ThrottlingException", "Message": "x"}}, "SynthesizeSpeech"
    )
    with patch("apps.riesgo.audio.boto3.client", return_value=cliente):
        resp = api.get(f"/api/municipios/{escenario}/audio?fecha=2024-09-10")
    assert resp.status_code == 503
    assert resp.json()["error"]["codigo"] == "audio_no_disponible"
