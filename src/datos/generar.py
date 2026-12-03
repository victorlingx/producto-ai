"""Genera `data/app.db` con datos FICTICIOS y reproducibles (random.seed(42)).

Uso: python -m src.datos.generar

Los nombres de colegios, establecimientos de salud, vias, referencias y puntos
criticos son inventados. El limite distrital es un poligono aproximado.
"""

import json
import random
import sqlite3
from pathlib import Path

from src.herramientas.geo import punto_en_poligono

# Poligono aproximado de Nuevo Chimbote (lat, lon), dibujado a mano. No es la capa oficial.
LIMITE_DISTRITAL = [
    (-9.105, -78.555),
    (-9.103, -78.500),
    (-9.128, -78.470),
    (-9.175, -78.480),
    (-9.182, -78.540),
    (-9.150, -78.566),
]

# Escenario fijo para la demo: alrededor del mercado hay un colegio, un puesto de salud,
# una via principal y un punto critico conocido.
MERCADO = (-9.1240, -78.5250)

VIAS_PRINCIPALES = [
    ("Av. Los Constructores", [(-9.110, -78.540), (-9.1240, -78.5250), (-9.140, -78.500)]),
    ("Av. del Litoral", [(-9.150, -78.560), (-9.160, -78.530), (-9.168, -78.495)]),
    ("Jr. Las Gaviotas", [(-9.115, -78.505), (-9.135, -78.520), (-9.160, -78.540)]),
]

REFERENCIAS = [
    ("mercado Los Pinos", *MERCADO),
    ("parque Las Brisas", -9.1300, -78.5400),
    ("losa deportiva El Carmen", -9.1450, -78.5100),
    ("paradero Santa Rosa", -9.1150, -78.5300),
    ("iglesia San Pedro Ficticio", -9.1550, -78.5250),
    ("canal de regadio Norte", -9.1100, -78.5150),
    ("plaza Las Palmeras", -9.1380, -78.4950),
    ("terminal de colectivos Sur", -9.1650, -78.5050),
    ("posta antigua del barrio Alameda", -9.1500, -78.5450),
    ("coliseo Villa Verde", -9.1200, -78.4900),
]

NIVELES = ["Inicial", "Primaria", "Secundaria"]
TIPOS_SALUD = ["Puesto de salud", "Centro de salud", "Clinica"]
NOMBRES = ["Los Andes", "San Martin", "Santa Ana", "El Progreso", "Las Flores", "Virgen del Mar",
           "Nuevo Horizonte", "Los Algarrobos", "La Esperanza", "Villa Sol", "El Pacifico", "Los Laureles"]

ESQUEMA = """
CREATE TABLE limite_distrital (id INTEGER PRIMARY KEY, geojson TEXT NOT NULL);
CREATE TABLE puntos_criticos (id INTEGER PRIMARY KEY, codigo TEXT NOT NULL, lat REAL NOT NULL,
    lon REAL NOT NULL, volumen_m3 REAL NOT NULL, estado TEXT NOT NULL CHECK (estado IN ('PC','PCP','PCR')));
CREATE TABLE colegios (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, nivel TEXT NOT NULL,
    lat REAL NOT NULL, lon REAL NOT NULL);
CREATE TABLE salud (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, tipo TEXT NOT NULL,
    lat REAL NOT NULL, lon REAL NOT NULL);
CREATE TABLE vias_principales (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, puntos TEXT NOT NULL);
CREATE TABLE referencias (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL);
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporte TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    prioridad TEXT NOT NULL CHECK (prioridad IN ('Alta','Media','Baja')),
    puntaje INTEGER NOT NULL,
    motivos TEXT NOT NULL,
    duplicado_de INTEGER REFERENCES tickets(id),
    estado TEXT NOT NULL CHECK (estado IN ('abierto','revision_humana','cerrado','falso')),
    remitente TEXT NOT NULL,
    creado_en TEXT NOT NULL,
    segundos_hasta_ticket REAL NOT NULL,
    traza TEXT NOT NULL
);
"""


def punto_aleatorio(rng: random.Random) -> tuple[float, float]:
    """Punto al azar dentro del poligono distrital (muestreo por rechazo)."""
    lats = [p[0] for p in LIMITE_DISTRITAL]
    lons = [p[1] for p in LIMITE_DISTRITAL]
    while True:
        lat = round(rng.uniform(min(lats), max(lats)), 6)
        lon = round(rng.uniform(min(lons), max(lons)), 6)
        if punto_en_poligono(lat, lon, LIMITE_DISTRITAL):
            return lat, lon


def generar(ruta: Path) -> None:
    """Borra y recrea la base en `ruta` con datos ficticios."""
    rng = random.Random(42)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.unlink(missing_ok=True)

    conexion = sqlite3.connect(ruta)
    # La base se regenera con la misma semilla: no hace falta esperar a que el disco confirme.
    conexion.execute("PRAGMA synchronous = OFF")
    try:
        conexion.executescript(f"BEGIN;\n{ESQUEMA}\nCOMMIT;")  # un solo commit: mucho mas rapido

        geojson = {
            "type": "Polygon",
            "coordinates": [[[lon, lat] for lat, lon in LIMITE_DISTRITAL + LIMITE_DISTRITAL[:1]]],
        }
        conexion.execute("INSERT INTO limite_distrital (geojson) VALUES (?)", (json.dumps(geojson),))

        # Escenario fijo junto al mercado (distancias aproximadas).
        lat_m, lon_m = MERCADO
        conexion.execute(
            "INSERT INTO colegios (nombre, nivel, lat, lon) VALUES (?, ?, ?, ?)",
            ("IE Los Pinos", "Primaria", lat_m + 0.0004, lon_m),  # ~45 m
        )
        conexion.execute(
            "INSERT INTO salud (nombre, tipo, lat, lon) VALUES (?, ?, ?, ?)",
            ("Puesto de salud Los Pinos", "Puesto de salud", lat_m, lon_m + 0.0007),  # ~77 m
        )
        conexion.execute(
            "INSERT INTO puntos_criticos (codigo, lat, lon, volumen_m3, estado) VALUES (?, ?, ?, ?, ?)",
            ("PC-001", lat_m - 0.0002, lon_m, 2.0, "PC"),  # ~22 m
        )

        for i in range(25):
            lat, lon = punto_aleatorio(rng)
            nombre = f"IE {rng.choice(NOMBRES)} N.o {800 + i}"
            conexion.execute(
                "INSERT INTO colegios (nombre, nivel, lat, lon) VALUES (?, ?, ?, ?)",
                (nombre, rng.choice(NIVELES), lat, lon),
            )
        for _ in range(8):
            lat, lon = punto_aleatorio(rng)
            tipo = rng.choice(TIPOS_SALUD)
            conexion.execute(
                "INSERT INTO salud (nombre, tipo, lat, lon) VALUES (?, ?, ?, ?)",
                (f"{tipo} {rng.choice(NOMBRES)}", tipo, lat, lon),
            )
        for i in range(2, 21):
            lat, lon = punto_aleatorio(rng)
            volumen = round(rng.uniform(0.3, 4.0), 1)
            estado = rng.choice(["PCR", "PC" if volumen >= 1.5 else "PCP"])
            conexion.execute(
                "INSERT INTO puntos_criticos (codigo, lat, lon, volumen_m3, estado) VALUES (?, ?, ?, ?, ?)",
                (f"PC-{i:03d}", lat, lon, volumen, estado),
            )

        for nombre, puntos in VIAS_PRINCIPALES:
            conexion.execute(
                "INSERT INTO vias_principales (nombre, puntos) VALUES (?, ?)", (nombre, json.dumps(puntos))
            )
        conexion.executemany("INSERT INTO referencias (nombre, lat, lon) VALUES (?, ?, ?)", REFERENCIAS)
        conexion.commit()
    finally:
        conexion.close()


def main() -> None:
    ruta = Path("data/app.db")
    generar(ruta)
    print(f"Base ficticia creada en {ruta}")


if __name__ == "__main__":
    main()
