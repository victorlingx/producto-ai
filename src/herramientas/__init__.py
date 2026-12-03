"""Registro de herramientas del agente.

Cada herramienta tiene un modelo Pydantic con sus argumentos. Ese modelo sirve para
dos cosas: generar la declaracion que lee el LLM (function calling nativo) y validar
los argumentos que el LLM envia antes de ejecutar nada.
"""

from dataclasses import dataclass
from typing import Callable, Literal

from google.genai import types
from pydantic import BaseModel, Field

from src.herramientas.buscar_duplicados import buscar_duplicados
from src.herramientas.buscar_normativa import buscar_normativa
from src.herramientas.buscar_puntos_sensibles import buscar_puntos_sensibles
from src.herramientas.calcular_prioridad import calcular_prioridad
from src.herramientas.crear_ticket import crear_ticket
from src.herramientas.reloj_sistema import reloj_sistema
from src.herramientas.ubicar_reporte import ubicar_reporte

Lat = Field(ge=-90, le=90, description="Latitud en grados decimales (WGS84).")
Lon = Field(ge=-180, le=180, description="Longitud en grados decimales (WGS84).")


class ArgsRelojSistema(BaseModel):
    pass


class ArgsUbicarReporte(BaseModel):
    lat: float | None = Field(default=None, ge=-90, le=90, description="Latitud si el vecino la dio; si no, null.")
    lon: float | None = Field(default=None, ge=-180, le=180, description="Longitud si el vecino la dio; si no, null.")
    referencia: str | None = Field(default=None, description="Lugar de referencia que dio el vecino; si no, null.")


class ArgsBuscarPuntosSensibles(BaseModel):
    lat: float = Lat
    lon: float = Lon
    radio_m: int = Field(default=100, gt=0, le=1000, description="Radio de busqueda en metros.")


class ArgsBuscarDuplicados(BaseModel):
    descripcion: str = Field(description="Descripcion breve del residuo reportado.")
    lat: float = Lat
    lon: float = Lon
    horas: int = Field(default=72, gt=0, le=720, description="Ventana de tiempo hacia atras, en horas.")


class ArgsCalcularPrioridad(BaseModel):
    categoria_volumen: Literal["PC", "PCP"] | None = Field(
        description="Categoria de volumen del reporte: PC (>= 1,5 m3), PCP (menor) o null si no hay volumen."
    )
    colegio_cerca: bool = Field(description="True si buscar_puntos_sensibles encontro algun colegio.")
    salud_cerca: bool = Field(description="True si buscar_puntos_sensibles encontro algun establecimiento de salud.")
    en_via_principal: bool = Field(description="Valor en_via_principal de buscar_puntos_sensibles.")
    punto_critico_cercano: bool = Field(description="Valor punto_critico_cercano de buscar_puntos_sensibles.")


class ArgsCrearTicket(BaseModel):
    """El reporte, el estado, el remitente y la traza los agrega el bucle del agente."""

    lat: float = Lat
    lon: float = Lon
    prioridad: Literal["Alta", "Media", "Baja"] = Field(description="Prioridad devuelta por calcular_prioridad.")
    puntaje: int = Field(description="Puntaje devuelto por calcular_prioridad.")
    motivos: list[str] = Field(description="Motivos devueltos por calcular_prioridad.")
    duplicado_de: int | None = Field(
        default=None, description="ticket_id del reporte original si buscar_duplicados encontro uno; si no, null."
    )


class ArgsBuscarNormativa(BaseModel):
    consulta: str = Field(
        min_length=1,
        description="Pregunta del vecino reformulada en pocas palabras clave, en español.",
    )


@dataclass(frozen=True)
class Herramienta:
    funcion: Callable[..., dict]
    argumentos: type[BaseModel]
    descripcion: str

    def declaracion(self, nombre: str) -> types.FunctionDeclaration:
        esquema = self.argumentos.model_json_schema()
        esquema.pop("title", None)
        esquema.pop("description", None)
        return types.FunctionDeclaration(name=nombre, description=self.descripcion, parameters_json_schema=esquema)


REGISTRO: dict[str, Herramienta] = {
    "reloj_sistema": Herramienta(
        reloj_sistema, ArgsRelojSistema, "Devuelve la fecha y hora actual en America/Lima (ISO 8601)."
    ),
    "ubicar_reporte": Herramienta(
        ubicar_reporte,
        ArgsUbicarReporte,
        "Valida que las coordenadas esten dentro de Nuevo Chimbote, o convierte una referencia conocida en "
        "coordenadas. Devuelve lat, lon y fuente, o un error que dice que pedir al vecino.",
    ),
    "buscar_puntos_sensibles": Herramienta(
        buscar_puntos_sensibles,
        ArgsBuscarPuntosSensibles,
        "Busca colegios y establecimientos de salud cercanos, si el punto esta sobre una via principal y si hay "
        "un punto critico conocido cerca. Usar despues de ubicar_reporte.",
    ),
    "buscar_duplicados": Herramienta(
        buscar_duplicados,
        ArgsBuscarDuplicados,
        "Busca tickets recientes a menos de 100 m del punto. Si hay candidatos, el nuevo ticket se vincula con "
        "duplicado_de.",
    ),
    "calcular_prioridad": Herramienta(
        calcular_prioridad,
        ArgsCalcularPrioridad,
        "Calcula prioridad, puntaje y motivos con la regla oficial del equipo. Es la unica forma de obtener la "
        "prioridad.",
    ),
    "crear_ticket": Herramienta(
        crear_ticket,
        ArgsCrearTicket,
        "Crea el ticket del reporte con la ubicacion validada y el resultado de calcular_prioridad. Llamar una sola vez.",
    ),
    "buscar_normativa": Herramienta(
        buscar_normativa,
        ArgsBuscarNormativa,
        "Busca articulos de normas sobre residuos solidos, limpieza publica y obligaciones del vecino. Devuelve "
        "hasta 3 fragmentos con norma y articulo, o encontrado=false si ninguna norma responde la consulta.",
    ),
}


def declaraciones(nombres: tuple[str, ...] | None = None) -> list[types.FunctionDeclaration]:
    """Declaraciones para Gemini; con `nombres`, solo las de esas herramientas."""
    return [h.declaracion(nombre) for nombre, h in REGISTRO.items() if nombres is None or nombre in nombres]
