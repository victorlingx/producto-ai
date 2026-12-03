"""Memoria semantica del agente con ChromaDB (CONTEXTO.md §11).

Por ahora solo la coleccion `normativa` (RAG): un fragmento por articulo (o por seccion,
si el texto es un resumen) de cada norma en data/normativa/. Los archivos de
data/normativa/excluidos/ no se indexan. La coleccion `reportes` (memoria episodica)
queda para despues.

chromadb y sentence-transformers se importan dentro de las funciones: cargarlos es lento
y el flujo de reportes no los necesita.
"""

import re
from functools import lru_cache
from pathlib import Path

RUTA_CHROMA = Path("data/chroma")
RUTA_NORMATIVA = Path("data/normativa")
MODELO_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"
NOMBRE_NORMATIVA = "normativa"

# Distancia coseno (0 = mismo sentido, 1 = sin relacion). [provisional] hasta calibrarlo
# con las preguntas de eval/desarrollo.jsonl (T8). Primera prueba con los resumenes: las
# preguntas con respuesta quedaron entre 0.42 y 0.62; las ajenas, en 0.73 o mas.
UMBRAL_NORMATIVA = 0.65

ERROR_NO_CARGADA = (
    "La normativa no está cargada todavía. Dile al vecino que por ahora no puedes consultar "
    "las normas y que lo intente más tarde."
)

INICIO_ARTICULO = re.compile(r"^\s*art[íi]culo\s+(\d+(?:[.-]\d+)*[a-z]?)", re.IGNORECASE)
# Resumen por secciones: "6. TITULO" seguido de una linea de guiones.
INICIO_SECCION = re.compile(r"^(\d+)\.\s+(\S.*)$")
LINEA_GUIONES = re.compile(r"^-{5,}$")
LINEA_IGUALES = re.compile(r"^={5,}$")


def funcion_embeddings():
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

    return SentenceTransformerEmbeddingFunction(model_name=MODELO_EMBEDDINGS)


def crear_cliente_chroma():
    import chromadb
    from chromadb.config import Settings

    return chromadb.PersistentClient(path=str(RUTA_CHROMA), settings=Settings(anonymized_telemetry=False))


@lru_cache(maxsize=1)
def coleccion_por_defecto():
    """La coleccion real en data/chroma. Se crea una sola vez: cargar el modelo tarda."""
    return coleccion_normativa(cliente=crear_cliente_chroma(), embeddings=funcion_embeddings())


def coleccion_normativa(cliente=None, embeddings=None):
    """Coleccion `normativa` con distancia coseno. Sin argumentos devuelve la real."""
    if cliente is None and embeddings is None:
        return coleccion_por_defecto()
    return cliente.get_or_create_collection(
        NOMBRE_NORMATIVA, embedding_function=embeddings, metadata={"hnsw:space": "cosine"}
    )


def fragmentar(texto: str, archivo: str = "") -> list[dict]:
    """Corta el texto de una norma en fragmentos (CONTEXTO.md §11).

    Acepta dos formatos, incluso mezclados:
    - Texto oficial: cabeceras `Norma:` y `Enlace:`, un fragmento por `Articulo N.-`.
    - Resumen: nombre en la linea `RESUMEN:` (hasta la linea `====`), un fragmento por
      seccion `N. TITULO` seguida de una linea de guiones.
    Si no hay nombre, usa el del archivo. Las lineas antes del primer fragmento se ignoran.
    """
    lineas = [linea.strip() for linea in texto.splitlines()]
    norma, enlace = archivo, ""
    en_resumen = False  # dentro del bloque RESUMEN: ... ====
    fragmentos: list[dict] = []

    for i, limpia in enumerate(lineas):
        minuscula = limpia.lower()
        if not fragmentos:
            if minuscula.startswith("norma:"):
                norma = limpia.split(":", 1)[1].strip()
                continue
            if minuscula.startswith("enlace:"):
                enlace = limpia.split(":", 1)[1].strip()
                continue
            if minuscula.startswith("resumen:"):
                norma, en_resumen = limpia.split(":", 1)[1].strip(), True
                continue
            if en_resumen:
                if LINEA_IGUALES.match(limpia):
                    en_resumen = False
                elif limpia:
                    norma = f"{norma} {limpia}"
                continue

        if LINEA_GUIONES.match(limpia) or LINEA_IGUALES.match(limpia):
            continue
        articulo = INICIO_ARTICULO.match(limpia)
        seccion = INICIO_SECCION.match(limpia)
        siguiente = next((l for l in lineas[i + 1:] if l), "")
        if articulo:
            numero = articulo.group(1)
            fragmentos.append({"articulo": numero, "referencia": f"artículo {numero}", "lineas": [limpia]})
        elif seccion and LINEA_GUIONES.match(siguiente):
            numero, titulo = seccion.groups()
            fragmentos.append({"articulo": f"s{numero}", "referencia": f"sección {numero}: {titulo}",
                               "lineas": [titulo]})
        elif fragmentos and limpia:
            fragmentos[-1]["lineas"].append(limpia)

    return [
        {"norma": norma, "enlace": enlace, "articulo": f["articulo"], "referencia": f["referencia"],
         "texto": " ".join(f["lineas"])}
        for f in fragmentos
    ]


def indexar_normativa(carpeta: Path = RUTA_NORMATIVA, coleccion=None) -> dict[str, int]:
    """Indexa cada .txt de `carpeta` (un fragmento por articulo) y quita lo que ya no existe.

    Devuelve cuantos articulos se cargaron de cada archivo.
    """
    coleccion = coleccion or coleccion_normativa()
    ids, documentos, metadatos = [], [], []
    conteo: dict[str, int] = {}
    for ruta in sorted(Path(carpeta).glob("*.txt")):
        fragmentos = fragmentar(ruta.read_text(encoding="utf-8"), archivo=ruta.stem)
        conteo[ruta.name] = len(fragmentos)
        vistos: dict[str, int] = {}
        for f in fragmentos:
            # Un mismo numero puede repetirse (p. ej. ley y anexo): se numera la repeticion.
            vistos[f["articulo"]] = vistos.get(f["articulo"], 0) + 1
            sufijo = f"#{vistos[f['articulo']]}" if vistos[f["articulo"]] > 1 else ""
            ids.append(f"{ruta.stem}:{f['articulo']}{sufijo}")
            documentos.append(f["texto"])
            metadatos.append({"norma": f["norma"], "articulo": f["articulo"], "referencia": f["referencia"],
                              "enlace": f["enlace"]})

    if ids:
        coleccion.upsert(ids=ids, documents=documentos, metadatas=metadatos)
    sobrantes = set(coleccion.get(include=[])["ids"]) - set(ids)
    if sobrantes:
        coleccion.delete(ids=sorted(sobrantes))
    return conteo


def consultar_normativa(consulta: str, n: int = 3) -> list[dict]:
    """Los `n` fragmentos mas cercanos a la consulta, con su distancia coseno."""
    coleccion = coleccion_normativa()
    if coleccion.count() == 0:
        raise RuntimeError(ERROR_NO_CARGADA)
    resultado = coleccion.query(query_texts=[consulta], n_results=min(n, coleccion.count()))
    return [
        {
            "norma": meta["norma"],
            "articulo": meta["articulo"],
            "referencia": meta.get("referencia", f"artículo {meta['articulo']}"),
            "enlace": meta["enlace"],
            "texto": documento,
            "distancia": round(float(distancia), 3),
        }
        for documento, meta, distancia in zip(
            resultado["documents"][0], resultado["metadatas"][0], resultado["distances"][0]
        )
    ]
