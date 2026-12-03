"""Funciones geometricas internas (no son herramientas del agente).

Coordenadas en grados decimales WGS84, como pares (lat, lon).
"""

import math

RADIO_TIERRA_M = 6_371_000


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en metros entre dos puntos (formula de haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * RADIO_TIERRA_M * math.asin(math.sqrt(a))


def punto_en_poligono(lat: float, lon: float, poligono: list[tuple[float, float]]) -> bool:
    """True si el punto esta dentro del poligono (ray casting)."""
    dentro = False
    n = len(poligono)
    for i in range(n):
        lat_a, lon_a = poligono[i]
        lat_b, lon_b = poligono[(i + 1) % n]
        if (lat_a > lat) != (lat_b > lat):
            lon_cruce = lon_a + (lat - lat_a) * (lon_b - lon_a) / (lat_b - lat_a)
            if lon < lon_cruce:
                dentro = not dentro
    return dentro


def _a_metros(lat: float, lon: float, lat_ref: float) -> tuple[float, float]:
    """Proyeccion plana local (equirectangular), suficiente para distancias cortas."""
    x = math.radians(lon) * RADIO_TIERRA_M * math.cos(math.radians(lat_ref))
    y = math.radians(lat) * RADIO_TIERRA_M
    return x, y


def distancia_a_polilinea_m(lat: float, lon: float, puntos: list[tuple[float, float]]) -> float:
    """Distancia minima en metros desde un punto a una linea formada por varios puntos."""
    px, py = _a_metros(lat, lon, lat)
    minima = math.inf
    for (lat_a, lon_a), (lat_b, lon_b) in zip(puntos, puntos[1:]):
        ax, ay = _a_metros(lat_a, lon_a, lat)
        bx, by = _a_metros(lat_b, lon_b, lat)
        dx, dy = bx - ax, by - ay
        largo2 = dx * dx + dy * dy
        t = 0.0 if largo2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / largo2))
        minima = min(minima, math.hypot(px - (ax + t * dx), py - (ay + t * dy)))
    return minima
