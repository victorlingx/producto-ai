"""Herramienta buscar_puntos_sensibles: colegios, salud, vias y puntos criticos cercanos."""

import json
import math
from contextlib import closing

from src.herramientas import bd
from src.herramientas.geo import distancia_a_polilinea_m, distancia_m

DISTANCIA_VIA_M = 30
DISTANCIA_PUNTO_CRITICO_M = 50
METROS_POR_GRADO = 111_320


def caja(lat: float, lon: float, radio_m: float) -> tuple[float, float, float, float]:
    """Rectangulo que contiene el circulo de busqueda, para filtrar en SQL."""
    d_lat = radio_m / METROS_POR_GRADO
    d_lon = radio_m / (METROS_POR_GRADO * math.cos(math.radians(lat)))
    return lat - d_lat, lat + d_lat, lon - d_lon, lon + d_lon


def cercanos(tabla_sql: str, columnas: str, lat: float, lon: float, radio_m: float) -> list[dict]:
    """Filas de `tabla_sql` a menos de `radio_m`, ordenadas por distancia.

    `tabla_sql` y `columnas` son constantes del codigo, nunca texto del usuario.
    """
    lat_min, lat_max, lon_min, lon_max = caja(lat, lon, radio_m)
    with closing(bd.conectar_lectura()) as conexion:
        filas = conexion.execute(
            f"SELECT {columnas}, lat, lon FROM {tabla_sql} WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
            (lat_min, lat_max, lon_min, lon_max),
        ).fetchall()
    resultado = []
    for fila in filas:
        distancia = distancia_m(lat, lon, fila["lat"], fila["lon"])
        if distancia <= radio_m:
            datos = {k: fila[k] for k in fila.keys() if k not in ("lat", "lon")}
            resultado.append({**datos, "distancia_m": round(distancia, 1)})
    return sorted(resultado, key=lambda x: x["distancia_m"])


def via_cercana(lat: float, lon: float) -> str | None:
    with closing(bd.conectar_lectura()) as conexion:
        vias = conexion.execute("SELECT nombre, puntos FROM vias_principales").fetchall()
    for via in vias:
        if distancia_a_polilinea_m(lat, lon, json.loads(via["puntos"])) <= DISTANCIA_VIA_M:
            return via["nombre"]
    return None


def buscar_puntos_sensibles(lat: float, lon: float, radio_m: int = 100) -> dict:
    """Busca colegios y establecimientos de salud dentro de `radio_m`, si el punto esta
    sobre una via principal y si hay un punto critico conocido cerca."""
    if radio_m <= 0:
        raise ValueError("radio_m debe ser mayor que 0.")
    via = via_cercana(lat, lon)
    puntos = cercanos("puntos_criticos", "codigo", lat, lon, DISTANCIA_PUNTO_CRITICO_M)
    return {
        "colegios": cercanos("colegios", "nombre, nivel", lat, lon, radio_m),
        "salud": cercanos("salud", "nombre, tipo", lat, lon, radio_m),
        "en_via_principal": via is not None,
        "via_principal": via,
        "punto_critico_cercano": bool(puntos),
        "punto_critico": puntos[0]["codigo"] if puntos else None,
    }
