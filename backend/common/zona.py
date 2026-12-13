"""La zona del negocio es America/La_Paz, no la del servidor ni la del navegador."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

LA_PAZ = ZoneInfo("America/La_Paz")


def hoy() -> date:
    return datetime.now(LA_PAZ).date()


def manana() -> date:
    return hoy() + timedelta(days=1)
