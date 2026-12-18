# Producto-AI

> **Prototipo académico** (curso de Agentes Inteligentes). Usa datos **ficticios**; no es un sistema oficial de ninguna municipalidad.

Agente de IA que convierte los mensajes de vecinos de **Nuevo Chimbote (Perú)** sobre acumulación de residuos en **tickets priorizados**, y responde dudas sobre la normativa de residuos y datos personales.

Se puede usar de dos formas:
- **Consola** (`python -m src.consola`): la versión de desarrollo, con toda la traza del agente.
- **Bot de Telegram** (`python -m src.telegram_bot`), **en beta**: simula cómo lo usaría un vecino en la versión final, desde el celular. Ver [Canal Telegram (beta)](#canal-telegram-beta).

## Qué hace

- **Reportes:** a partir de un mensaje libre como *"hay como 2 m3 de desmonte frente al mercado Los Pinos"*, el agente:
  1. extrae los datos (tipo de residuo, volumen, referencia o GPS);
  2. ubica el punto dentro del distrito;
  3. busca colegios, establecimientos de salud, vías principales y puntos críticos cercanos;
  4. detecta reportes duplicados;
  5. calcula la prioridad (Alta / Media / Baja) con una regla fija;
  6. guarda el ticket en SQLite.
- **Consultas:** si el mensaje es una duda (*"¿qué pasa con mis datos personales si hago un reporte?"*), busca en los textos de las normas y responde citando la fuente, o dice que no encontró la respuesta en vez de inventarla.
- **Traza visible:** la consola muestra todo el razonamiento del agente (Thought → Action → Observation). Con el bot de Telegram, el vecino solo ve la respuesta final y la traza aparece en la terminal donde corre el bot.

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

**Stack:** Python 3.11+, `google-genai` (Gemini), Pydantic, SQLite, ChromaDB, sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`) y `httpx` (API de bots de Telegram).

## Cómo calcula el agente

Los cálculos los hace código Python determinista; el LLM solo decide qué herramienta llamar y con qué datos.

**Ubicación (`ubicar_reporte`)**
- **Con GPS:** comprueba que el punto esté dentro del límite del distrito con *ray casting* (cuenta cuántas veces una línea desde el punto cruza el polígono: impar = dentro).
- **Con referencia:** normaliza el texto (minúsculas, sin tildes) y lo compara con los lugares conocidos de la tabla `referencias`. Acepta frases como *"frente al mercado Los Pinos"* porque basta con que contenga el nombre. Si no coincide, pide GPS u otra referencia.

**Puntos sensibles (`buscar_puntos_sensibles`)**
- Distancias con la **fórmula de haversine** (distancia real sobre la esfera terrestre).
- Para no recorrer toda la tabla, primero filtra en SQL con una caja de lat/lon que contiene el círculo de búsqueda y luego mide la distancia exacta.
- Radios: colegios y salud a **100 m**, puntos críticos conocidos a **50 m**, vía principal a **30 m** (distancia del punto al segmento más cercano de la vía, en una proyección plana local).

**Duplicados (`buscar_duplicados`)**: tickets no marcados como falsos, creados en las **últimas 72 h** y a **≤ 100 m**, ordenados por cercanía. Si hay uno, el nuevo ticket se vincula con `duplicado_de`.

**Prioridad (`calcular_prioridad`)**: suma de puntos con umbrales propuestos por el equipo (no son normas oficiales).

| Criterio | Puntos |
|---|---|
| Volumen ≥ 1,5 m³ (punto crítico, guía MEF/OEFA) / menor o sin estimar | 3 / 1 |
| Colegio a menos de 100 m | +2 |
| Establecimiento de salud a menos de 100 m | +2 |
| Sobre vía principal | +1 |
| Punto crítico conocido cerca (reincidencia) | +1 |

**Alta** si el puntaje es ≥ 5, **Media** si es 3–4 y **Baja** si es menor. El máximo es 9 (el caso del ejemplo del mercado Los Pinos).

**Guardas antes de crear el ticket:** la categoría de volumen se calcula del reporte, no la elige el LLM. `crear_ticket` se rechaza si la prioridad, el puntaje o los motivos no son exactamente los de `calcular_prioridad`, si la lat/lon no son las de `ubicar_reporte` o si ya existe un ticket en ese reporte. Si se agotan las vueltas (5 para reportes, 3 para consultas) con ubicación válida, se crea el ticket en `revision_humana` con una prioridad provisional basada solo en el volumen.

**Normativa (`buscar_normativa`)**: cada artículo o sección es un fragmento con su embedding. Se recuperan los 3 más parecidos por **distancia coseno** y solo se usan los que están a ≤ **0,65** (valor provisional). Si ninguno pasa ese umbral, el agente responde que no encontró la respuesta.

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

## Canal Telegram (beta)

> **Estado: beta.** Sirve para probar el agente con usuarios reales desde el celular y mostrar cómo funcionaría la versión final. Todavía no está preparado para uso público continuo (ver [Limitaciones](#limitaciones-de-la-beta)).

### Por qué Telegram

El canal previsto para la versión final es **WhatsApp**, porque es el que más usan los vecinos. Sin embargo, sus vías oficiales (WhatsApp Cloud API de Meta o proveedores como Twilio) exigen verificar una empresa, configurar un número y exponer un webhook público. Eso no es viable para un prototipo académico con poco tiempo.

Telegram ofrece la misma experiencia para el vecino (un chat en el celular, con texto y ubicación) y además:
- crear un bot es gratis e inmediato con @BotFather, sin verificar empresa ni número;
- no necesita URL pública ni servidor web: el bot puede correr en una PC común;
- el código del agente no cambia, así que pasar después a WhatsApp solo requiere reemplazar la capa del canal.

Una interfaz web se descartó porque se aleja más de la experiencia final (un chat de mensajería).

### Cómo está construido

Todo el canal está en un solo archivo, `src/telegram_bot.py`. **El núcleo del agente (`src/agente.py`) y las herramientas no se modificaron**: el bot hace lo mismo que la consola, pero recibe y responde mensajes por Telegram.

| Decisión | Justificación |
|---|---|
| Reutiliza el agente de la consola | Un solo comportamiento, ya probado. Las mismas guardas deterministas, defensa contra inyección y revisión humana aplican en ambos canales. |
| *Long polling* (`getUpdates`) en lugar de webhook | No necesita URL pública, HTTPS ni servidor web. Basta con una PC conectada a internet. |
| `httpx` en lugar de una librería de bots | Ya venía instalado con `google-genai`. Son pocas llamadas a la API (`getUpdates`, `sendMessage`, `sendChatAction`) y se evita una dependencia más. |
| Ubicación nativa de Telegram | El vecino puede enviar su ubicación con 📎 → Ubicación, que llega como coordenadas GPS y evita referencias ambiguas. Si solo envía la ubicación, el bot le pide que describa el residuo. |
| Reporte pendiente por chat | Si el agente pide un dato que falta, el siguiente mensaje de esa persona completa el mismo reporte, igual que en la consola. Cada chat tiene su propio pendiente. `/cancelar` lo descarta. |
| Seudónimo en lugar del id de Telegram | En los tickets el remitente se guarda como `telegram:<hash>` (SHA-256 con la sal `SAL_HASH`), nunca con el id real. Aplica los principios de finalidad y proporcionalidad de la Ley 29733. |
| Precarga de la normativa al arrancar | Cargar el modelo de embeddings y ChromaDB toma unos 45–50 s. Hacerlo al inicio evita que el primer vecino que pregunte por una norma espere ese tiempo. |
| Respuestas con fuentes | En las consultas de normativa, el bot agrega al final la norma y la sección que usó, igual que la consola. |
| Errores que no detienen el bot | Si falla Gemini, la red o el envío a un usuario, el error se muestra en la terminal y el bot sigue atendiendo. |
| Traza en la terminal | El vecino ve solo la respuesta, pero la terminal muestra el razonamiento completo, útil para demostraciones y depuración. |

### Cómo correrlo

1. En Telegram, crea un bot con **@BotFather** (`/newbot`) y copia el token que te entrega.
2. Agrega al `.env` de la raíz:
   ```
   TELEGRAM_TOKEN=token_de_botfather
   SAL_HASH=un_texto_largo_y_secreto
   ```
   `SAL_HASH` lo inventas tú. No lo cambies después, o los seudónimos de los vecinos ya registrados dejarán de coincidir.
3. Con los datos ya preparados (ver [Cómo correrlo](#cómo-correrlo-windows-cmd)), arranca el bot:
   ```cmd
   python -m src.telegram_bot
   ```
4. Espera el mensaje `Bot @... escuchando` y envía `/start` al bot desde Telegram.

### Comandos del bot

| Comando | Qué hace |
|---|---|
| `/start` | Muestra la bienvenida: qué puede reportar el vecino, cómo enviar la ubicación y qué puede preguntar. |
| `/ayuda` | Vuelve a mostrar esas instrucciones en cualquier momento. |
| `/cancelar` | Descarta un reporte a medias, cuando el agente pidió un dato y el vecino prefiere empezar de nuevo. |

El bot registra estos comandos en Telegram al arrancar, así que aparecen en el menú al escribir `/`. Para reportar o consultar no hace falta ningún comando: basta con escribir el mensaje o enviar la ubicación.

### Limitaciones de la beta

- **Corre en una PC local:** el bot solo responde mientras el programa está abierto y la PC encendida. Los mensajes enviados mientras está apagado se atienden al volver a arrancarlo (Telegram los guarda hasta 24 h).
- **Atiende un mensaje a la vez:** si varias personas escriben al mismo tiempo, las demás esperan unos segundos. Alcanza para pruebas con pocos usuarios.
- **Solo texto y ubicación:** fotos, audios y stickers todavía no se procesan.
- **Los reportes pendientes viven en memoria:** si se reinicia el bot, se pierde un reporte que estaba a medias. Los tickets ya creados sí quedan guardados en SQLite.

### Próximos pasos hacia la versión final

- Migrar el canal a **WhatsApp** (Cloud API de Meta) reutilizando el mismo agente.
- Desplegar en un servidor en la nube 24/7 (al menos 2 GB de RAM, por el modelo de embeddings), con **webhook** en lugar de *polling*.
- Atender varios mensajes en paralelo y pasar de SQLite a PostgreSQL.
- Aceptar fotos del punto de acumulación como evidencia.
- Agregar registros y monitoreo del servicio.

## Datos

Los colegios, establecimientos de salud, vías, referencias, puntos críticos y el límite del distrito son **ficticios**. Los genera `src/datos/generar.py` con semilla fija, así que siempre salen iguales. Los textos de `data/normativa/` son resúmenes de normas peruanas (D.L. 1278 y Ley 29733) y no reemplazan al texto oficial.

Para agregar una norma, pon un `.txt` (UTF-8) en `data/normativa/` y vuelve a ejecutar `python -m src.datos.indexar_normativa`. Sirven dos formatos:
- **Texto oficial:** líneas `Norma:` y `Enlace:`, y luego `Artículo 1.- …`. Se cita por artículo.
- **Resumen:** línea `RESUMEN: …` entre líneas `====`, y secciones `1. TÍTULO` con una línea de guiones debajo. Se cita por sección.
