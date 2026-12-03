"""Conexiones a SQLite con minimo privilegio.

Las herramientas de consulta usan `conectar_lectura` (mode=ro). Solo `crear_ticket`
usa `conectar_escritura`.
"""

import sqlite3
from pathlib import Path

RUTA_BD = Path("data/app.db")


def conectar_lectura() -> sqlite3.Connection:
    """Abre la base en solo lectura; falla si no existe."""
    conexion = sqlite3.connect(f"file:{RUTA_BD.as_posix()}?mode=ro", uri=True)
    conexion.row_factory = sqlite3.Row
    return conexion


def conectar_escritura() -> sqlite3.Connection:
    """Abre la base en lectura y escritura (solo para crear_ticket y el generador)."""
    conexion = sqlite3.connect(f"file:{RUTA_BD.as_posix()}?mode=rw", uri=True)
    conexion.row_factory = sqlite3.Row
    return conexion
