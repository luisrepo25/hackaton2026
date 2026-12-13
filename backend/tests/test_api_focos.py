"""CU-06: endpoint de focos reales (GET /api/focos)."""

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
def escenario_focos():
    """Crea municipios Alfa y Beta y dos focos en Alfa para el 2024-09-10 (hora Bolivia)."""
    alfa, _, _ = datos.crear_base()
    with connection.cursor() as cur:
        # 2024-09-10 18:00 UTC = 2024-09-10 14:00 America/La_Paz (dentro de Alfa: -62.8, -16.8)
        cur.execute(
            "INSERT INTO foco_calor (fuente, adquirido_en, geom, confianza, frp_mw) "
            "VALUES ('VIIRS_NOAA20_SP', '2024-09-10T18:00:00Z', "
            "ST_SetSRID(ST_MakePoint(-62.8, -16.8), 4326), 'h', 25.4)"
        )
        # 2024-09-11 02:00 UTC = 2024-09-10 22:00 America/La_Paz (sigue siendo 2024-09-10 en Bolivia)
        cur.execute(
            "INSERT INTO foco_calor (fuente, adquirido_en, geom, confianza, frp_mw) "
            "VALUES ('VIIRS_NOAA20_SP', '2024-09-11T02:00:00Z', "
            "ST_SetSRID(ST_MakePoint(-62.75, -16.75), 4326), 'n', NULL)"
        )
    return {"alfa": alfa}


def test_focos_caso_feliz(api, escenario_focos):
    r = api.get("/api/focos", {"fecha": "2024-09-10"})
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["fecha"] == "2024-09-10"
    assert cuerpo["type"] == "FeatureCollection"
    assert cuerpo["total"] == 2
    assert len(cuerpo["features"]) == 2
    primero = cuerpo["features"][0]
    assert primero["geometry"] == {"type": "Point", "coordinates": [-62.8, -16.8]}
    assert primero["properties"] == {"municipio_id": escenario_focos["alfa"], "confianza": "h", "frp_mw": 25.4}
    assert cuerpo["features"][1]["properties"]["frp_mw"] is None


def test_focos_sin_datos(api, escenario_focos):
    r = api.get("/api/focos", {"fecha": "2024-09-11"})
    assert r.status_code == 200
    assert r.json() == {"fecha": "2024-09-11", "type": "FeatureCollection", "total": 0, "features": []}


def test_focos_sin_fecha_usa_manana(api, escenario_focos, monkeypatch):
    monkeypatch.setattr("apps.territorio.views.manana", lambda: date(2024, 9, 10))
    r = api.get("/api/focos")
    assert r.status_code == 200
    assert r.json()["fecha"] == "2024-09-10"
    assert r.json()["total"] == 2


def test_focos_fecha_invalida(api):
    r = api.get("/api/focos", {"fecha": "10/09/2024"})
    assert r.status_code == 400
    assert r.json()["error"]["codigo"] == "fecha_invalida"


def test_focos_se_guardan_en_cache(api, escenario_focos, django_assert_num_queries):
    api.get("/api/focos", {"fecha": "2024-09-10"})
    with django_assert_num_queries(0):
        assert api.get("/api/focos", {"fecha": "2024-09-10"}).status_code == 200
