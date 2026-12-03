"""Herramienta crear_ticket: la UNICA que escribe en la base."""

import json
from contextlib import closing
from typing import Literal

from src.esquemas import Reporte
from src.herramientas import bd
from src.herramientas.reloj_sistema import reloj_sistema

ESTADOS_DEL_AGENTE = ("abierto", "revision_humana")


def crear_ticket(
    reporte: Reporte,
    lat: float,
    lon: float,
    prioridad: Literal["Alta", "Media", "Baja"],
    puntaje: int,
    motivos: list[str],
    duplicado_de: int | None = None,
    *,
    estado: str = "abierto",
    remitente: str = "consola",
    segundos_hasta_ticket: float = 0.0,
    traza: list[dict] | None = None,
) -> dict:
    """Guarda el ticket y devuelve su identificador.

    El agente solo puede crear tickets `abierto` o `revision_humana`; cerrar o marcar
    falso lo hace el supervisor.
    """
    if estado not in ESTADOS_DEL_AGENTE:
        raise ValueError(f"El agente solo puede crear tickets en estado {ESTADOS_DEL_AGENTE}.")
    with closing(bd.conectar_escritura()) as conexion, conexion:
        cursor = conexion.execute(
            """INSERT INTO tickets (reporte, lat, lon, prioridad, puntaje, motivos, duplicado_de,
                   estado, remitente, creado_en, segundos_hasta_ticket, traza)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                reporte.model_dump_json(),
                lat,
                lon,
                prioridad,
                puntaje,
                json.dumps(motivos, ensure_ascii=False),
                duplicado_de,
                estado,
                remitente,
                reloj_sistema()["ahora"],
                round(segundos_hasta_ticket, 2),
                json.dumps(traza or [], ensure_ascii=False, default=str),
            ),
        )
        return {"ticket_id": cursor.lastrowid}
