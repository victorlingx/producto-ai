"""Herramienta reloj_sistema: el LLM no conoce la hora real, la pide al entorno."""

from datetime import datetime
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("America/Lima")


def ahora() -> datetime:
    """Fecha y hora actual en America/Lima (uso interno)."""
    return datetime.now(ZONA)


def reloj_sistema() -> dict:
    """Devuelve la fecha y hora actual en America/Lima, en formato ISO 8601."""
    return {"ahora": ahora().isoformat(timespec="seconds")}
