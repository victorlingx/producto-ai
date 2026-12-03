"""Herramienta ubicar_reporte: valida coordenadas o resuelve una referencia (solo lectura)."""

import json
import unicodedata
from contextlib import closing

from src.herramientas import bd
from src.herramientas.geo import punto_en_poligono

ERROR_FUERA = "Las coordenadas están fuera de Nuevo Chimbote. Pide al vecino otra ubicación o una referencia."
ERROR_REFERENCIA = "No conozco esa referencia. Pide al vecino coordenadas GPS u otra referencia cercana."
ERROR_SIN_UBICACION = "Falta la ubicación. Pide al vecino coordenadas GPS o una referencia cercana."
ERROR_INCOMPLETA = "Falta lat o lon. Envía ambas coordenadas o solo la referencia."


def normalizar(texto: str) -> str:
    """Minusculas y sin tildes, para comparar referencias."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def leer_limite() -> list[tuple[float, float]]:
    with closing(bd.conectar_lectura()) as conexion:
        fila = conexion.execute("SELECT geojson FROM limite_distrital LIMIT 1").fetchone()
    anillo = json.loads(fila["geojson"])["coordinates"][0]
    return [(lat, lon) for lon, lat in anillo]


def ubicar_reporte(lat: float | None, lon: float | None, referencia: str | None) -> dict:
    """Ubica el reporte: valida que las coordenadas esten dentro del distrito o
    busca la referencia entre los lugares conocidos."""
    if (lat is None) != (lon is None):
        raise ValueError(ERROR_INCOMPLETA)

    if lat is not None:
        if not punto_en_poligono(lat, lon, leer_limite()):
            raise ValueError(ERROR_FUERA)
        return {"lat": lat, "lon": lon, "fuente": "gps"}

    if not referencia or not referencia.strip():
        raise ValueError(ERROR_SIN_UBICACION)

    buscado = normalizar(referencia)
    with closing(bd.conectar_lectura()) as conexion:
        filas = conexion.execute("SELECT nombre, lat, lon FROM referencias").fetchall()
    # La referencia del vecino suele ser una frase ("frente al mercado X"): se acepta
    # si contiene el nombre conocido o si el nombre contiene lo que escribio.
    for fila in filas:
        nombre = normalizar(fila["nombre"])
        if nombre in buscado or buscado in nombre:
            return {"lat": fila["lat"], "lon": fila["lon"], "fuente": f"referencia: {fila['nombre']}"}
    raise ValueError(ERROR_REFERENCIA)
