"""CU-01, CU-02, CU-06: endpoints de riesgo. Cada uno tiene caso feliz, caso sin datos y caso de validacion."""

from datetime import date

import pytest
from django.db import connection
from rest_framework.test import APIClient

from tests import datos

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def escenario():
    """Alfa: propagacion 0.80 (extremo). Beta: inicio 0.10 (bajo). Fecha 2024-09-10."""
    alfa, beta, ejecucion = datos.crear_base()
    pid_alfa = datos.crear_prediccion(alfa, ejecucion, "2024-09-10", 0.80)
    datos.crear_prediccion(beta, ejecucion, "2024-09-10", 0.10, tipo="inicio")
    datos.crear_clima(alfa, "2024-09-10")
    return {"alfa": alfa, "beta": beta, "pid_alfa": pid_alfa}


def assert_error(resp, status, codigo):
    assert resp.status_code == status
    assert resp.json()["error"]["codigo"] == codigo
    assert resp.json()["error"]["mensaje"]


# ---------- GET /api/riesgo ----------
def test_mapa_caso_feliz(api, escenario):
    r = api.get("/api/riesgo", {"fecha": "2024-09-10"})
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["type"] == "FeatureCollection"
    assert cuerpo["fecha_real"] == "2024-09-10" and cuerpo["es_respaldo"] is False
    assert cuerpo["actualizado_en"]
    por_nombre = {f["properties"]["municipio"]: f for f in cuerpo["features"]}
    assert set(por_nombre) == {"Alfa", "Beta"}
    alfa = por_nombre["Alfa"]
    assert alfa["geometry"]["type"] == "MultiPolygon"
    assert alfa["properties"]["nivel"] == "extremo" and alfa["properties"]["color_hex"] == "#C62828"
    assert alfa["properties"]["tipo_riesgo"] == "propagacion" and alfa["properties"]["probabilidad"] == 0.8
    assert por_nombre["Beta"]["properties"]["nivel"] == "bajo"
    assert por_nombre["Beta"]["properties"]["tipo_riesgo"] == "inicio"


def test_mapa_usa_umbrales_del_tipo_inicio(api):
    """0.30 es 'moderado' como propagacion pero 'alto' como inicio; el inicio nunca llega a extremo."""
    alfa, beta, ejecucion = datos.crear_base()
    datos.crear_prediccion(alfa, ejecucion, "2024-09-10", 0.30, tipo="propagacion")
    datos.crear_prediccion(beta, ejecucion, "2024-09-10", 0.30, tipo="inicio")
    niveles = {
        f["properties"]["municipio"]: f["properties"]["nivel"]
        for f in api.get("/api/riesgo", {"fecha": "2024-09-10"}).json()["features"]
    }
    assert niveles == {"Alfa": "moderado", "Beta": "alto"}


def test_mapa_sin_fecha_usa_manana_y_cae_al_respaldo(api, escenario, monkeypatch):
    monkeypatch.setattr("apps.riesgo.views.manana", lambda: date(2026, 12, 13))
    cuerpo = api.get("/api/riesgo").json()
    assert cuerpo["fecha"] == "2026-12-13"
    assert cuerpo["fecha_real"] == "2024-09-10" and cuerpo["es_respaldo"] is True


def test_mapa_sin_datos(api):
    assert_error(api.get("/api/riesgo", {"fecha": "2024-09-10"}), 404, "sin_datos")


def test_mapa_fecha_invalida(api, escenario):
    assert_error(api.get("/api/riesgo", {"fecha": "10/09/2024"}), 400, "fecha_invalida")


def test_mapa_se_guarda_en_cache(api, escenario, django_assert_num_queries):
    api.get("/api/riesgo", {"fecha": "2024-09-10"})
    with django_assert_num_queries(1):  # solo fn_fecha_disponible; el mapa sale de la cache
        assert api.get("/api/riesgo", {"fecha": "2024-09-10"}).status_code == 200


# ---------- GET /api/riesgo/fechas ----------
def test_fechas_caso_feliz(api, escenario):
    r = api.get("/api/riesgo/fechas").json()
    assert r == {"fechas": ["2024-09-10"], "primera": "2024-09-10", "ultima": "2024-09-10"}


def test_fechas_sin_datos(api):
    assert api.get("/api/riesgo/fechas").json() == {"fechas": [], "primera": None, "ultima": None}


# ---------- GET /api/municipios ----------
def test_municipios_lista(api, escenario):
    r = api.get("/api/municipios")
    assert r.status_code == 200
    assert [m["nombre"] for m in r.json()] == ["Alfa", "Beta"]
    assert set(r.json()[0]) == {"id", "nombre", "provincia"}  # liviana: sin geometria


def test_municipios_sin_datos(api):
    assert api.get("/api/municipios").json() == []


# ---------- GET /api/municipios/{id}/riesgo ----------
def test_detalle_caso_feliz(api, escenario):
    r = api.get(f"/api/municipios/{escenario['alfa']}/riesgo", {"fecha": "2024-09-10", "perfil": "productor"})
    assert r.status_code == 200
    c = r.json()
    assert c["municipio"]["nombre"] == "Alfa" and c["municipio"]["provincia"] == "Provincia Uno"
    assert c["riesgo"]["nivel"] == "extremo" and c["riesgo"]["tipo_riesgo"] == "propagacion"
    # v_factores_texto redondea los valores a enteros (31.5 -> 32): es el comportamiento de la vista actual
    assert [f["texto"] for f in c["factores"]] == [
        "12 focos cerca en 3 dias",
        "viento de 32 km/h",
        "humedad de solo 22 %",
    ]
    assert c["factores"][1]["valor"] == 31.5  # el valor exacto sigue disponible
    assert c["recomendacion"] == {
        "perfil": "productor",
        "titular": "No quemes hoy",
        "origen": "plantilla",
        "acciones": ["Avisa a tus vecinos", "Ten agua a mano"],
    }
    assert c["clima"]["temp_max_c"] == 34.2 and c["clima"]["tipo"] == "observado"


def test_detalle_perfil_sin_recomendacion_y_sin_clima(api, escenario):
    r = api.get(f"/api/municipios/{escenario['beta']}/riesgo", {"fecha": "2024-09-10", "perfil": "ciudad"})
    assert r.status_code == 200
    assert r.json()["recomendacion"] is None and r.json()["clima"] is None


def test_detalle_perfil_invalido(api, escenario):
    assert_error(api.get(f"/api/municipios/{escenario['alfa']}/riesgo", {"perfil": "alcalde"}), 400, "perfil_invalido")


def test_detalle_fecha_invalida(api, escenario):
    assert_error(api.get(f"/api/municipios/{escenario['alfa']}/riesgo", {"fecha": "ayer"}), 400, "fecha_invalida")


def test_detalle_municipio_inexistente(api, escenario):
    assert_error(api.get("/api/municipios/9999/riesgo"), 404, "no_encontrado")


def test_detalle_sin_datos(api):
    alfa, _, _ = datos.crear_base()
    assert_error(api.get(f"/api/municipios/{alfa}/riesgo", {"fecha": "2024-09-10"}), 404, "sin_datos")


def test_detalle_municipio_sin_prediccion_en_esa_fecha(api, escenario):
    # Gamma existe pero no tiene prediccion el 2024-09-10
    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO municipio (codigo_ine, nombre, provincia_id, geom) SELECT '9001003', 'Gamma', "
            "provincia_id, geom FROM municipio WHERE nombre = 'Alfa' RETURNING id"
        )
        gamma = cur.fetchone()[0]
    assert_error(api.get(f"/api/municipios/{gamma}/riesgo", {"fecha": "2024-09-10"}), 404, "sin_datos")


def test_metodo_no_permitido_usa_el_formato_de_errores(api, escenario):
    assert_error(api.post("/api/riesgo", {}), 405, "metodo_no_permitido")


def test_mapa_se_comprime_con_gzip(api, escenario):
    r = api.get("/api/riesgo", {"fecha": "2024-09-10"}, headers={"accept-encoding": "gzip"})
    assert r.status_code == 200
    assert r.headers["Content-Encoding"] == "gzip"
