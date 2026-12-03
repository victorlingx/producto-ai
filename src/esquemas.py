"""Modelos Pydantic del agente (CONTEXTO.md §6).

Las descripciones de los campos llegan al LLM dentro del JSON Schema.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

TipoResiduo = Literal["domiciliario", "desmonte", "voluminoso", "organico", "mixto", "otro"]

UMBRAL_PUNTO_CRITICO_M3 = 1.5  # guia MEF/OEFA, Indicador 3.4


class Reporte(BaseModel):
    """Reporte de un vecino convertido en registro estructurado."""

    texto_original: str = Field(description="Texto del vecino, copiado tal cual.")
    tipo_residuo: TipoResiduo = Field(
        description=(
            "Tipo principal de residuo: domiciliario (basura de casa), desmonte (escombros de "
            "construccion), voluminoso (muebles, colchones), organico (restos de comida, poda), "
            "mixto (varios tipos) u otro."
        )
    )
    volumen_estimado_m3: float | None = Field(
        default=None,
        ge=0,
        description=(
            "Volumen estimado en metros cubicos si el vecino da una pista (bolsas, carretillas, "
            "'un monton grande'). Null si no hay forma de estimarlo."
        ),
    )
    referencia: str | None = Field(
        default=None,
        description="Lugar de referencia que menciona el vecino (p. ej. 'frente al mercado'). Null si no hay.",
    )
    lat: float | None = Field(
        default=None, ge=-90, le=90, description="Latitud en grados decimales si el vecino la da. Nunca inventarla."
    )
    lon: float | None = Field(
        default=None, ge=-180, le=180, description="Longitud en grados decimales si el vecino la da. Nunca inventarla."
    )
    es_reporte_valido: bool = Field(
        description="True si el mensaje reporta una acumulacion de residuos; False si es otro tema, broma o spam."
    )
    motivo_si_no_valido: str | None = Field(
        default=None, description="Motivo breve cuando es_reporte_valido es False. Null en otro caso."
    )

    @model_validator(mode="after")
    def exigir_motivo(self) -> "Reporte":
        if not self.es_reporte_valido and not self.motivo_si_no_valido:
            raise ValueError("motivo_si_no_valido es obligatorio cuando es_reporte_valido es False")
        return self

    @property
    def categoria_volumen(self) -> Literal["PC", "PCP"] | None:
        """'PC' si el volumen llega al umbral, 'PCP' si es menor, None si no hay volumen."""
        if self.volumen_estimado_m3 is None:
            return None
        return "PC" if self.volumen_estimado_m3 >= UMBRAL_PUNTO_CRITICO_M3 else "PCP"


class Ticket(BaseModel):
    """Ticket creado por el agente y gestionado por el supervisor."""

    id: int = Field(description="Identificador autoincremental en SQLite.")
    reporte: Reporte = Field(description="Reporte que origino el ticket.")
    lat: float = Field(ge=-90, le=90, description="Latitud validada dentro del distrito.")
    lon: float = Field(ge=-180, le=180, description="Longitud validada dentro del distrito.")
    prioridad: Literal["Alta", "Media", "Baja"] = Field(description="Prioridad calculada por calcular_prioridad.")
    puntaje: int = Field(description="Puntaje total de la regla de prioridad.")
    motivos: list[str] = Field(description="Un texto por cada criterio que sumo puntos.")
    duplicado_de: int | None = Field(default=None, description="Ticket original si este es un duplicado.")
    estado: Literal["abierto", "revision_humana", "cerrado", "falso"] = Field(description="Estado del ticket.")
    remitente: str = Field(description="'consola' en E1; hash del telefono en E2.")
    creado_en: datetime = Field(description="Fecha y hora de creacion, de reloj_sistema.")
    segundos_hasta_ticket: float = Field(ge=0, description="Segundos desde que llego el reporte hasta el ticket.")
    traza: list[dict] = Field(description="Pasos Thought/Action/Observation del agente.")
