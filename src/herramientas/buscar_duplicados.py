"""Herramienta buscar_duplicados (version basica de E1): tiempo + distancia.

Todavia sin memoria semantica (ChromaDB); `descripcion` se acepta para no cambiar la
firma cuando se agregue.
"""

from contextlib import closing
from datetime import datetime, timedelta

from src.herramientas import bd
from src.herramientas.buscar_puntos_sensibles import caja
from src.herramientas.geo import distancia_m
from src.herramientas.reloj_sistema import ahora

DISTANCIA_DUPLICADO_M = 100


def buscar_duplicados(descripcion: str, lat: float, lon: float, horas: int = 72) -> dict:
    """Busca tickets creados en las ultimas `horas` a menos de 100 m del punto."""
    if horas <= 0:
        raise ValueError("horas debe ser mayor que 0.")
    desde = ahora() - timedelta(hours=horas)
    lat_min, lat_max, lon_min, lon_max = caja(lat, lon, DISTANCIA_DUPLICADO_M)
    with closing(bd.conectar_lectura()) as conexion:
        filas = conexion.execute(
            """SELECT id, lat, lon, creado_en, prioridad, json_extract(reporte, '$.tipo_residuo') AS tipo
               FROM tickets
               WHERE estado != 'falso' AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?""",
            (lat_min, lat_max, lon_min, lon_max),
        ).fetchall()

    candidatos = []
    for fila in filas:
        if datetime.fromisoformat(fila["creado_en"]) < desde:
            continue
        distancia = distancia_m(lat, lon, fila["lat"], fila["lon"])
        if distancia <= DISTANCIA_DUPLICADO_M:
            candidatos.append({
                "ticket_id": fila["id"],
                "distancia_m": round(distancia, 1),
                "creado_en": fila["creado_en"],
                "tipo_residuo": fila["tipo"],
                "prioridad": fila["prioridad"],
            })
    return {"candidatos": sorted(candidatos, key=lambda c: c["distancia_m"])}
