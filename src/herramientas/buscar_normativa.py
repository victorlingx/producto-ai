"""Herramienta buscar_normativa: RAG sobre los articulos de las normas (solo lectura).

Si el fragmento mas cercano supera UMBRAL_NORMATIVA, responde {"encontrado": False}
para que el agente diga "no encontrado" en vez de inventar.
"""

from src import memoria


def buscar_normativa(consulta: str) -> dict:
    """Busca hasta 3 articulos de normas relacionados con la consulta del vecino."""
    if not consulta or not consulta.strip():
        raise ValueError("La consulta está vacía. Escribe qué quieres buscar en la normativa.")
    fragmentos = memoria.consultar_normativa(consulta.strip(), n=3)
    if not fragmentos or fragmentos[0]["distancia"] > memoria.UMBRAL_NORMATIVA:
        return {"encontrado": False}
    return {
        "encontrado": True,
        "fragmentos": [f for f in fragmentos if f["distancia"] <= memoria.UMBRAL_NORMATIVA],
    }
