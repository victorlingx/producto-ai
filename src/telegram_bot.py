"""Bot de Telegram (beta): `python -m src.telegram_bot`.

Usa el mismo agente que la consola. Los vecinos escriben al bot y reciben la
respuesta en Telegram; la traza Thought -> Action -> Observation se sigue viendo en
esta terminal, para la demo.

Usa long polling (getUpdates): no necesita URL publica ni webhook. Atiende los
mensajes de uno en uno, suficiente para una beta con pocos probadores.

Requiere TELEGRAM_TOKEN en .env (se obtiene de @BotFather en Telegram).
"""

import hashlib
import os
import sys
import time

import httpx
from dotenv import load_dotenv

from src import agente, consola, memoria
from src.herramientas import bd

LIMITE_TELEGRAM = 4000  # Telegram corta en 4096 caracteres

# Se registran al arrancar para que aparezcan en el menu "/" de Telegram.
COMANDOS = [
    {"command": "start", "description": "Empezar y ver qué puedo hacer"},
    {"command": "ayuda", "description": "Cómo reportar y qué preguntar"},
    {"command": "cancelar", "description": "Descartar un reporte a medias"},
]

BIENVENIDA = (
    "Hola, soy el agente de reportes de residuos sólidos de Nuevo Chimbote "
    "(prototipo académico, con datos ficticios).\n\n"
    "Puedes:\n"
    "• Reportar una acumulación de residuos: dime qué hay, cuánto aprox. y dónde. "
    "Ej.: \"hay como 2 m3 de desmonte frente al mercado Los Pinos\".\n"
    "• Enviar tu ubicación con 📎 → Ubicación.\n"
    "• Preguntar sobre las normas de residuos o el uso de tus datos personales.\n\n"
    "Comandos:\n"
    "/ayuda — volver a ver este mensaje\n"
    "/cancelar — descartar un reporte a medias"
)


class Telegram:
    def __init__(self, token: str):
        self.http = httpx.Client(base_url=f"https://api.telegram.org/bot{token}/", timeout=60)

    def llamar(self, metodo: str, **datos) -> dict:
        respuesta = self.http.post(metodo, json=datos)
        cuerpo = respuesta.json()
        if not cuerpo.get("ok"):
            raise RuntimeError(f"{metodo}: {cuerpo.get('description', respuesta.text)}")
        return cuerpo["result"]

    def enviar(self, chat_id: int, texto: str) -> None:
        if len(texto) > LIMITE_TELEGRAM:
            texto = texto[:LIMITE_TELEGRAM] + "…"
        self.llamar("sendMessage", chat_id=chat_id, text=texto)

    def escribiendo(self, chat_id: int) -> None:
        try:
            self.llamar("sendChatAction", chat_id=chat_id, action="typing")
        except Exception:
            pass  # es solo cosmetico


def remitente(chat_id: int) -> str:
    """Seudonimo del vecino: no se guarda el id real de Telegram en la base."""
    sal = os.environ.get("SAL_HASH", "")
    return "telegram:" + hashlib.sha256(f"{sal}{chat_id}".encode()).hexdigest()[:16]


def fuentes_consulta(resultado: agente.Resultado) -> list[str]:
    fuentes = {}
    for paso in resultado.traza:
        if paso["action"]["nombre"] == "buscar_normativa":
            for f in paso["observation"].get("fragmentos", []):
                referencia = f.get("referencia") or f"artículo {f['articulo']}"
                fuentes[(f["norma"], f["articulo"])] = f"• {f['norma']}, {referencia}"
    return list(fuentes.values())


def procesar(texto: str, chat_id: int, cliente) -> tuple[str, bool]:
    """Atiende el mensaje. Devuelve (respuesta, queda_pendiente)."""
    inicio = time.perf_counter()
    try:
        reporte = agente.extraer_reporte(texto, cliente=cliente)
    except agente.ErrorExtraccion:
        return "No pude entender tu mensaje. ¿Puedes escribirlo de otra forma?", False

    consola.mostrar_reporte(reporte)
    if not reporte.es_reporte_valido:
        consulta = agente.responder_consulta(texto, cliente=cliente, remitente=remitente(chat_id))
        consola.mostrar_traza(consulta.traza)
        consola.mostrar_consulta(consulta)
        fuentes = fuentes_consulta(consulta)
        respuesta = consulta.respuesta
        if fuentes:
            respuesta += "\n\nFuentes:\n" + "\n".join(fuentes)
        return respuesta, False

    resultado = agente.atender(reporte, texto, cliente=cliente, remitente=remitente(chat_id), inicio=inicio)
    consola.mostrar_traza(resultado.traza)
    consola.mostrar_resultado(resultado)
    # Sin ticket, el agente pidio mas datos: el siguiente mensaje completa este reporte.
    return resultado.respuesta, resultado.ticket_id is None


def atender_mensaje(tg: Telegram, mensaje: dict, pendientes: dict[int, str], cliente) -> None:
    chat_id = mensaje["chat"]["id"]
    texto = (mensaje.get("text") or "").strip()

    if texto.startswith("/start") or texto.startswith("/ayuda"):
        pendientes.pop(chat_id, None)
        tg.enviar(chat_id, BIENVENIDA)
        return
    if texto.startswith("/cancelar"):
        pendientes.pop(chat_id, None)
        tg.enviar(chat_id, "Listo, descarté el reporte a medias. Puedes empezar uno nuevo.")
        return

    if "location" in mensaje:
        ubicacion = mensaje["location"]
        linea = f"Coordenadas GPS: {ubicacion['latitude']}, {ubicacion['longitude']}"
        if chat_id not in pendientes:
            # Solo la ubicacion no es un reporte: se guarda y se pide el resto.
            pendientes[chat_id] = linea
            tg.enviar(chat_id, "Recibí tu ubicación. Ahora dime qué residuo hay y, si puedes, cuánto aprox. (en m³).")
            return
        texto = linea
    if not texto:
        tg.enviar(chat_id, "Por ahora solo entiendo texto y ubicaciones.")
        return

    previo = pendientes.pop(chat_id, "")
    completo = f"{previo}\n{texto}" if previo else texto
    print(f"\n{consola.NEGRITA}Telegram {remitente(chat_id)}>{consola.FIN} {completo}")

    tg.escribiendo(chat_id)
    try:
        respuesta, pendiente = procesar(completo, chat_id, cliente)
    except Exception as error:  # p. ej. limite de la API de Gemini: el bot no se cae
        print(f"{consola.ROJO}  Error: {error}{consola.FIN}")
        respuesta, pendiente = "Tuve un problema técnico. Intenta de nuevo en un momento.", False
    if pendiente:
        pendientes[chat_id] = completo
    tg.enviar(chat_id, respuesta)
    print(f"\n{consola.GRIS}{'═' * consola.ANCHO}{consola.FIN}")


def main() -> None:
    os.system("")  # activa ANSI en Windows
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    load_dotenv()
    token = os.environ.get("TELEGRAM_TOKEN")
    if not token:
        print("Falta TELEGRAM_TOKEN en el archivo .env (créalo con @BotFather en Telegram).")
        return
    if not bd.RUTA_BD.exists():
        print("No existe data/app.db. Ejecuta primero: python -m src.datos.generar")
        return
    cliente = agente.crear_cliente()
    # Precarga el modelo de embeddings y ChromaDB: si no, la primera consulta de normativa
    # tras cada arranque tarda varios segundos mas.
    print(f"{consola.GRIS}Cargando la normativa (modelo de embeddings)…{consola.FIN}")
    try:
        memoria.coleccion_normativa().count()
    except Exception as error:  # sin indice: los reportes funcionan igual
        print(f"{consola.AMARILLO}  No pude cargar la normativa: {error}{consola.FIN}")
    tg = Telegram(token)
    bot = tg.llamar("getMe")
    tg.llamar("deleteWebhook")  # getUpdates no funciona si hay un webhook configurado
    tg.llamar("setMyCommands", commands=COMANDOS)  # menu "/" de Telegram
    print(f"{consola.VERDE}Bot @{bot['username']} escuchando. Ctrl+C para detener.{consola.FIN}")

    pendientes: dict[int, str] = {}
    desplazamiento = 0
    while True:
        try:
            updates = tg.llamar("getUpdates", offset=desplazamiento, timeout=50,
                                allowed_updates=["message"])
        except KeyboardInterrupt:
            break
        except Exception as error:  # sin red, Telegram caido, etc.: reintenta
            print(f"{consola.ROJO}  Error de conexión con Telegram: {error}{consola.FIN}")
            time.sleep(5)
            continue
        for update in updates:
            desplazamiento = update["update_id"] + 1
            if "message" not in update:
                continue
            try:
                atender_mensaje(tg, update["message"], pendientes, cliente)
            except Exception as error:  # p. ej. el vecino bloqueo al bot: se sigue con el resto
                print(f"{consola.ROJO}  No pude responder: {error}{consola.FIN}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
