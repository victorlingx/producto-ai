"""Indexa los textos de data/normativa/ en ChromaDB (data/chroma/).

Uso: python -m src.datos.indexar_normativa

La primera vez descarga el modelo de embeddings (~470 MB). Se puede volver a ejecutar
cuando cambien los textos: actualiza los articulos y quita los que ya no estan.
"""

import sys

from src import memoria


def main() -> None:
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    carpeta = memoria.RUTA_NORMATIVA
    if not carpeta.exists() or not any(carpeta.glob("*.txt")):
        print(f"No hay archivos .txt en {carpeta}/. Agrega un .txt por norma (formato en README.md).")
        return
    print("Indexando normativa (la primera vez descarga el modelo de embeddings)…")
    conteo = memoria.indexar_normativa(carpeta)
    for archivo, cantidad in conteo.items():
        aviso = "  ← no se encontró ningún 'Artículo N.-' ni sección 'N. TÍTULO' + guiones" if cantidad == 0 else ""
        print(f"  {archivo}: {cantidad} fragmento(s){aviso}")
    print(f"Listo: {sum(conteo.values())} fragmentos en {memoria.RUTA_CHROMA}/")


if __name__ == "__main__":
    main()
