"""CU-05: copiloto en streaming SSE (POST /api/copiloto). Bedrock siempre simulado."""

import json

import pytest
from botocore.exceptions import ReadTimeoutError
from rest_framework.test import APIClient

from apps.copiloto.models import ConsultaCopiloto
from tests import datos

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def escenario():
    alfa, beta, ejecucion = datos.crear_base()
    datos.crear_prediccion(alfa, ejecucion, "2024-09-10", 0.80)
    datos.crear_prediccion(beta, ejecucion, "2024-09-10", 0.10, tipo="inicio")
    datos.crear_clima(alfa, "2024-09-10")
    return {"alfa": alfa, "beta": beta}


def _parsear_sse(resp):
    cuerpo = b"".join(resp.streaming_content).decode("utf-8")
    eventos = []
    for bloque in cuerpo.strip().split("\n\n"):
        if not bloque.strip():
            continue
        nombre, payload = None, None
        for linea in bloque.splitlines():
            if linea.startswith("event: "):
                nombre = linea[7:]
            elif linea.startswith("data: "):
                payload = json.loads(linea[6:])
        eventos.append((nombre, payload))
    return eventos


def test_copiloto_caso_feliz_bedrock_simulado(api, escenario, monkeypatch):
    capturado = {}

    class BedrockFalso:
        def converse_stream(self, **kwargs):
            capturado["kwargs"] = kwargs
            return {
                "stream": iter(
                    [
                        {"contentBlockDelta": {"delta": {"text": "No quemes en Alfa "}}},
                        {"contentBlockDelta": {"delta": {"text": "el 2024-09-10 sin permiso de la ABT."}}},
                        {"messageStop": {"stopReason": "end_turn"}},
                        {"metadata": {"usage": {"inputTokens": 110, "outputTokens": 18}}},
                    ]
                )
            }

    monkeypatch.setattr("apps.copiloto.servicio._cliente_bedrock", lambda: BedrockFalso())

    r = api.post(
        "/api/copiloto",
        {
            "municipio_id": escenario["alfa"],
            "perfil": "productor",
            "fecha": "2024-09-10",
            "pregunta": "¿Puedo quemar mañana?",
        },
        format="json",
        REMOTE_ADDR="190.10.20.30",
        HTTP_USER_AGENT="PytestAgent",
    )
    assert r.status_code == 200
    assert r["Content-Type"] == "text/event-stream"

    eventos = _parsear_sse(r)
    assert eventos[0][0] == "meta"
    assert eventos[0][1]["municipio"]["nombre"] == "Alfa"
    assert eventos[0][1]["fecha_real"] == "2024-09-10"
    deltas = [p["texto"] for n, p in eventos if n == "delta"]
    assert "".join(deltas) == "No quemes en Alfa el 2024-09-10 sin permiso de la ABT."
    assert eventos[-1] == (
        "done",
        {"origen": "bedrock", "bloqueado_guardrail": False, "fecha_real": "2024-09-10"},
    )

    # Verifica que solo datos de la BD llegaron al prompt y que el prompt cita reglas clave
    sistema = capturado["kwargs"]["system"][0]["text"]
    usuario = capturado["kwargs"]["messages"][0]["content"][0]["text"]
    assert "120 palabras" in sistema and "ABT" in sistema
    assert "Alfa" in usuario and "2024-09-10" in usuario and "No quemes hoy" in usuario

    # Verifica auditoria en BD sin guardar IP en claro
    reg = ConsultaCopiloto.objects.get()
    assert reg.tokens_entrada == 110 and reg.tokens_salida == 18
    assert reg.bloqueado_guardrail is False
    assert "190.10.20.30" not in reg.cliente_hash
    assert len(reg.cliente_hash) == 64


def test_copiloto_guardrail_bloquea(api, escenario, monkeypatch):
    class BedrockGuardrail:
        def converse_stream(self, **kwargs):
            return {
                "stream": iter(
                    [
                        {"messageStop": {"stopReason": "guardrail_intervened"}},
                        {"metadata": {"usage": {"inputTokens": 80, "outputTokens": 0}}},
                    ]
                )
            }

    monkeypatch.setattr("apps.copiloto.servicio._cliente_bedrock", lambda: BedrockGuardrail())

    r = api.post(
        "/api/copiloto",
        {"municipio_id": escenario["alfa"], "perfil": "productor", "fecha": "2024-09-10", "pregunta": "hola"},
        format="json",
    )
    assert r.status_code == 200
    eventos = _parsear_sse(r)
    assert eventos[-1][1]["bloqueado_guardrail"] is True
    assert "ABT" in "".join(p["texto"] for n, p in eventos if n == "delta")
    assert ConsultaCopiloto.objects.get().bloqueado_guardrail is True


def test_copiloto_respaldo_si_bedrock_falla_o_timeout(api, escenario, monkeypatch):
    class BedrockTimeout:
        def converse_stream(self, **kwargs):
            raise ReadTimeoutError(endpoint_url="https://bedrock-runtime.us-east-1.amazonaws.com")

    monkeypatch.setattr("apps.copiloto.servicio._cliente_bedrock", lambda: BedrockTimeout())

    r = api.post(
        "/api/copiloto",
        {
            "municipio_id": escenario["alfa"],
            "perfil": "productor",
            "fecha": "2024-09-10",
            "pregunta": "¿Qué hago hoy?",
        },
        format="json",
    )
    assert r.status_code == 200
    eventos = _parsear_sse(r)
    texto = "".join(p["texto"] for n, p in eventos if n == "delta")
    assert "No quemes hoy" in texto and "2024-09-10" in texto
    assert eventos[-1][1]["origen"] == "respaldo"
    assert ConsultaCopiloto.objects.get().modelo_llm is None


def test_copiloto_limite_20_consultas_por_hora(api, escenario, monkeypatch):
    llamado = False

    def no_debe_llamarse():
        nonlocal llamado
        llamado = True
        raise AssertionError("No debe invocar Bedrock al pasar el limite")

    monkeypatch.setattr("apps.copiloto.servicio._cliente_bedrock", no_debe_llamarse)
    monkeypatch.setattr("apps.copiloto.servicio.consultas_ultima_hora", lambda _: 20)

    r = api.post(
        "/api/copiloto",
        {"municipio_id": escenario["alfa"], "perfil": "productor", "fecha": "2024-09-10", "pregunta": "¿Riesgo?"},
        format="json",
    )
    assert r.status_code == 429
    assert r.json()["error"]["codigo"] == "limite_consultas"
    assert llamado is False


def test_copiloto_validaciones_y_sin_datos(api, escenario):
    # Pregunta vacia
    r = api.post("/api/copiloto", {"municipio_id": escenario["alfa"], "pregunta": "   "}, format="json")
    assert r.status_code == 400 and r.json()["error"]["codigo"] == "pregunta_invalida"

    # Perfil invalido
    r = api.post(
        "/api/copiloto",
        {"municipio_id": escenario["alfa"], "perfil": "alcalde", "pregunta": "Hola"},
        format="json",
    )
    assert r.status_code == 400 and r.json()["error"]["codigo"] == "perfil_invalido"

    # Fecha invalida
    r = api.post(
        "/api/copiloto",
        {"municipio_id": escenario["alfa"], "fecha": "ayer", "pregunta": "Hola"},
        format="json",
    )
    assert r.status_code == 400 and r.json()["error"]["codigo"] == "fecha_invalida"

    # Municipio inexistente
    r = api.post("/api/copiloto", {"municipio_id": 9999, "pregunta": "Hola"}, format="json")
    assert r.status_code == 404 and r.json()["error"]["codigo"] == "no_encontrado"


def test_copiloto_sin_datos(api):
    alfa, _, _ = datos.crear_base()
    r = api.post("/api/copiloto", {"municipio_id": alfa, "pregunta": "¿Cómo está el riesgo?"}, format="json")
    assert r.status_code == 404 and r.json()["error"]["codigo"] == "sin_datos"


def test_respaldo_cambia_segun_la_pregunta():
    from apps.copiloto.servicio import texto_respaldo

    detalle = {
        "riesgo": {"nivel_nombre": "Alto", "probabilidad": 0.8, "tipo_riesgo": "propagacion"},
        "recomendacion": {"titular": "No quemes hoy", "acciones": ["Llama a la brigada"]},
        "factores": [{"texto": "89 focos cerca hoy"}],
        "clima": {"temp_max_c": 35, "humedad_min_pct": 20, "viento_max_kmh": 30, "precipitacion_mm": 0},
    }
    muni = {"nombre": "San Ignacio"}
    quemar = texto_respaldo(muni, "2024-09-15", detalle, "¿Puedo quemar mañana?")
    clima = texto_respaldo(muni, "2024-09-15", detalle, "¿Hará viento o lluvia?")
    causas = texto_respaldo(muni, "2024-09-15", detalle, "¿Por qué está alto?")
    assert "No quemes hoy" in quemar
    assert "35 C" in clima and "No quemes hoy" not in clima
    assert "89 focos cerca hoy" in causas
    assert len({quemar, clima, causas}) == 3
    assert all("2024-09-15" in t and "ABT" in t for t in (quemar, clima, causas))
