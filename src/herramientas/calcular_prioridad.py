"""Herramienta calcular_prioridad: regla determinista (CONTEXTO.md §9).

Umbrales propuestos por el equipo, no normas oficiales. El LLM nunca decide la prioridad.
"""

from typing import Literal


def calcular_prioridad(
    categoria_volumen: Literal["PC", "PCP"] | None,
    colegio_cerca: bool,
    salud_cerca: bool,
    en_via_principal: bool,
    punto_critico_cercano: bool,
) -> dict:
    """Calcula prioridad, puntaje y motivos a partir de los criterios del reporte."""
    puntaje = 0
    motivos = []
    if categoria_volumen == "PC":
        puntaje += 3
        motivos.append("Volumen de punto crítico (≥ 1,5 m³)")
    else:
        puntaje += 1
        motivos.append("Volumen menor o no estimado")
    if colegio_cerca:
        puntaje += 2
        motivos.append("Colegio a menos de 100 m")
    if salud_cerca:
        puntaje += 2
        motivos.append("Establecimiento de salud a menos de 100 m")
    if en_via_principal:
        puntaje += 1
        motivos.append("Sobre vía principal")
    if punto_critico_cercano:
        puntaje += 1
        motivos.append("Punto crítico conocido (reincidencia)")

    if puntaje >= 5:
        prioridad = "Alta"
    elif puntaje >= 3:
        prioridad = "Media"
    else:
        prioridad = "Baja"
    return {"prioridad": prioridad, "puntaje": puntaje, "motivos": motivos}
