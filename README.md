# Producto-AI

> **Prototipo académico** (curso de Agentes Inteligentes). Usa datos **ficticios**; no es un sistema oficial de ninguna municipalidad.

Agente de IA que convierte los mensajes de vecinos de **Nuevo Chimbote (Perú)** sobre acumulación de residuos en **tickets priorizados**, y responde dudas sobre la normativa de residuos y datos personales.

## Qué hace

- **Reportes:** a partir de un mensaje libre como *"hay como 2 m3 de desmonte frente al mercado Los Pinos"*, el agente:
  1. extrae los datos (tipo de residuo, volumen, referencia o GPS);
  2. ubica el punto dentro del distrito;
  3. busca colegios, establecimientos de salud, vías principales y puntos críticos cercanos;
  4. detecta reportes duplicados;
  5. calcula la prioridad (Alta / Media / Baja) con una regla fija;
  6. guarda el ticket en SQLite.
- **Consultas:** si el mensaje es una duda (*"¿qué pasa con mis datos personales si hago un reporte?"*), busca en los textos de las normas y responde citando la fuente, o dice que no encontró la respuesta en vez de inventarla.
- **Traza visible:** la consola muestra todo el razonamiento del agente (Thought → Action → Observation).

## Técnicas aplicadas

| Técnica | Cómo se aplica |
|---|---|
| Extracción estructurada | Gemini responde con un JSON que sigue un esquema Pydantic (`response_schema`). Si no cumple el esquema, se reintenta enviándole el error. |
| Function calling nativo | Cada herramienta tiene un modelo Pydantic que describe sus argumentos al LLM y los valida antes de ejecutarla. |
| Bucle ReAct escrito a mano | Thought → Action → Observation, con un límite de vueltas y sin frameworks de agentes. |
| Self-healing | Los errores de las herramientas vuelven al modelo como Observation, para que se corrija. |
| Guardas deterministas | La prioridad y la ubicación nunca las decide el LLM. Se crea un solo ticket por reporte y el SQL va parametrizado. |
| Mínimo privilegio | Cada flujo solo puede usar sus herramientas. La base se abre en solo lectura salvo para crear tickets. |
| Defensa contra inyección | El texto del vecino va delimitado y se trata como dato, nunca como instrucción. |
| Revisión humana (HITL) | Los casos que el agente no logra completar quedan en `revision_humana`. |
| Agentic RAG con umbral | El modelo decide cuándo buscar en la normativa (ChromaDB + embeddings multilingües). Si nada es lo bastante parecido, responde "no encontrado". |

**Stack:** Python 3.11+, `google-genai` (Gemini), Pydantic, SQLite, ChromaDB y sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`).

## Cómo correrlo (Windows, cmd)

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Crea un archivo `.env` en la raíz con tu clave de [Google AI Studio](https://aistudio.google.com/apikey):

```
GEMINI_API_KEY=tu_clave
GEMINI_MODEL=nombre_del_modelo_gemini_flash
```

Prepara los datos y abre la consola:

```cmd
python -m src.datos.generar              :: crea data/app.db con datos ficticios (borra los tickets previos)
python -m src.datos.indexar_normativa    :: indexa data/normativa/*.txt (la 1.ª vez descarga ~470 MB)
python -m src.consola
```

### Ejemplos

**Reporte:**

```
Vecino> Hay como 2 m3 de desmonte frente al mercado Los Pinos
```

→ Ubica la referencia y encuentra un colegio, un puesto de salud, una vía principal y un punto crítico cercanos. Crea un **ticket con prioridad Alta** (puntaje 9) y muestra los motivos.

**Consulta sobre normativa:**

```
Vecino> ¿Qué pasa con mis datos personales si hago un reporte?
```

→ Busca en la normativa y responde citando la **Ley N° 29733, sección 6** (confidencialidad y seguridad), junto con las fuentes consultadas.

Si la referencia no es conocida (*"basura frente a la bodega Don Lucho"*), el agente pide coordenadas GPS u otra referencia en lugar de inventar la ubicación.

## Datos

Los colegios, establecimientos de salud, vías, referencias, puntos críticos y el límite del distrito son **ficticios**. Los genera `src/datos/generar.py` con semilla fija, así que siempre salen iguales. Los textos de `data/normativa/` son resúmenes de normas peruanas (D.L. 1278 y Ley 29733) y no reemplazan al texto oficial.

Para agregar una norma, pon un `.txt` (UTF-8) en `data/normativa/` y vuelve a ejecutar `python -m src.datos.indexar_normativa`. Sirven dos formatos:
- **Texto oficial:** líneas `Norma:` y `Enlace:`, y luego `Artículo 1.- …`. Se cita por artículo.
- **Resumen:** línea `RESUMEN: …` entre líneas `====`, y secciones `1. TÍTULO` con una línea de guiones debajo. Se cita por sección.
