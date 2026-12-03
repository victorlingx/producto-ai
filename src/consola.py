"""Interfaz de consola (E1): `python -m src.consola`.

Muestra un encabezado, el analisis del mensaje, la traza
Thought -> Action -> Observation y el ticket resultante. Si el mensaje no es un
reporte, lo atiende como consulta de normativa (RAG) y muestra las fuentes.
"""

import json
import os
import shutil
import sys
import textwrap
import time

from src import agente
from src.herramientas import bd

# Colores ANSI (os.system("") los activa en la consola de Windows).
GRIS, CIAN, AMARILLO, VERDE, ROJO, NEGRITA, FIN = (
    "\033[90m", "\033[96m", "\033[93m", "\033[92m", "\033[91m", "\033[1m", "\033[0m"
)
COLOR_PRIORIDAD = {"Alta": ROJO, "Media": AMARILLO, "Baja": VERDE}

ANCHO = min(shutil.get_terminal_size((90, 20)).columns, 100) - 2

BANNER = r"""
        _____________
       |_____________|
        | | | | | | |       ____                _            _                _    ___
        | | | | | | |      |  _ \ _ __ ___   __| |_   _  ___| |_ ___         / \  |_ _|
        | | | | | | |      | |_) | '__/ _ \ / _` | | | |/ __| __/ _ \ _____ / _ \  | |
        | | | | | | |      |  __/| | | (_) | (_| | |_| | (__| || (_) |_____/ ___ \ | |
        |_|_|_|_|_|_|      |_|   |_|  \___/ \__,_|\__,_|\___|\__\___/     /_/   \_\___|
"""


def encabezado() -> None:
    print(f"{VERDE}{BANNER}{FIN}")
    print(f"{NEGRITA}  Agente de reportes de residuos sólidos · Nuevo Chimbote{FIN}")
    print(f"{GRIS}  Datos ficticios generados con semilla 42 (data/app.db) · no son datos oficiales{FIN}")
    print(f"{GRIS}  Escribe un reporte (texto, coordenadas o una referencia) o una duda sobre normas.{FIN}")
    print(f"{GRIS}  'salir' para terminar.{FIN}\n")


def seccion(titulo: str) -> None:
    linea = "─" * max(ANCHO - len(titulo) - 4, 4)
    print(f"\n{NEGRITA}{CIAN}── {titulo} {linea}{FIN}")


def campo(etiqueta: str, valor, color: str = "") -> None:
    print(f"  {etiqueta:<18}: {color}{valor}{FIN if color else ''}")


def envolver(texto: str, sangria: int) -> str:
    """Parte texto largo en lineas del ancho de la consola, con sangria a partir de la segunda."""
    return textwrap.fill(texto, width=ANCHO, subsequent_indent=" " * sangria)


def resumir(observacion: dict, limite: int = 220) -> str:
    texto = json.dumps(observacion, ensure_ascii=False)
    return texto if len(texto) <= limite else texto[:limite] + "…"


def mostrar_reporte(reporte) -> None:
    seccion("1. Análisis del mensaje")
    campo("¿Es un reporte?", "sí" if reporte.es_reporte_valido else "no",
          VERDE if reporte.es_reporte_valido else ROJO)
    if not reporte.es_reporte_valido:
        campo("Motivo", reporte.motivo_si_no_valido)
        return
    campo("Tipo de residuo", reporte.tipo_residuo)
    if reporte.volumen_estimado_m3 is None:
        campo("Volumen", "no indicado")
    else:
        categoria = {"PC": "punto crítico (≥ 1.5 m³)", "PCP": "punto crítico potencial (< 1.5 m³)"}
        campo("Volumen", f"{reporte.volumen_estimado_m3} m³ · {categoria[reporte.categoria_volumen]}")
    campo("Referencia", reporte.referencia or "—")
    coordenadas = f"{reporte.lat}, {reporte.lon}" if reporte.lat is not None else "—"
    campo("Coordenadas GPS", coordenadas)


def mostrar_traza(traza: list[dict]) -> None:
    seccion("2. Razonamiento del agente (Thought → Action → Observation)")
    if not traza:
        print(f"  {GRIS}(no usó herramientas){FIN}")
    for paso in traza:
        if paso["thought"]:
            print(f"\n  {CIAN}{NEGRITA}[{paso['vuelta']}] Thought:{FIN} "
                  f"{envolver(paso['thought'], 16).lstrip()}")
        accion = paso["action"]
        args = json.dumps(accion["args"], ensure_ascii=False)
        print(f"      {AMARILLO}Action:{FIN} {accion['nombre']}({args})")
        color = ROJO if "error" in paso["observation"] else GRIS
        print(f"      {color}Obs.  : {envolver(resumir(paso['observation']), 14).lstrip()}{FIN}")


def ultima_observacion(traza: list[dict], herramienta: str) -> dict | None:
    """Devuelve la ultima observacion sin error de una herramienta."""
    for paso in reversed(traza):
        if paso["action"]["nombre"] == herramienta and "error" not in paso["observation"]:
            return paso["observation"]
    return None


def mostrar_resultado(resultado: agente.Resultado) -> None:
    seccion("3. Resultado")
    traza = resultado.traza
    if resultado.ticket_id is not None:
        prioridad = ultima_observacion(traza, "calcular_prioridad") or {}
        ubicacion = ultima_observacion(traza, "ubicar_reporte") or {}
        duplicados = (ultima_observacion(traza, "buscar_duplicados") or {}).get("candidatos", [])
        nivel = prioridad.get("prioridad", resultado.prioridad or "—")

        campo("Ticket", f"#{resultado.ticket_id}", NEGRITA)
        campo("Prioridad", nivel, NEGRITA + COLOR_PRIORIDAD.get(nivel, ""))
        if "puntaje" in prioridad:
            campo("Puntaje", prioridad["puntaje"])
        motivos = prioridad.get("motivos") or []
        campo("Motivos", motivos[0] if motivos else "—")
        for motivo in motivos[1:]:
            print(f"  {'':<18}  {motivo}")
        if ubicacion:
            campo("Ubicación", f"{ubicacion['lat']}, {ubicacion['lon']} ({ubicacion.get('fuente', '')})")
        if duplicados:
            cercano = duplicados[0]
            campo("Posible duplicado", f"{len(duplicados)} cercano(s); el más próximo a "
                                       f"{cercano.get('distancia_m', '?')} m")
        campo("Estado", resultado.estado)
        campo("Tiempo", f"{resultado.segundos_hasta_ticket} s hasta el ticket")
    else:
        campo("Ticket", "no creado", AMARILLO)
        campo("Estado", resultado.estado)

    print(f"\n  {VERDE}{NEGRITA}Respuesta al vecino:{FIN}")
    for linea in resultado.respuesta.splitlines():
        print(f"  {envolver(linea, 2)}")


def mostrar_consulta(resultado: agente.Resultado) -> None:
    """Respuesta a una duda de normativa, con las fuentes que recupero el RAG."""
    seccion("3. Respuesta")
    print(f"  {VERDE}{NEGRITA}Agente:{FIN}")
    for linea in resultado.respuesta.splitlines():
        print(f"  {envolver(linea, 2)}")

    fuentes = {}
    for paso in resultado.traza:
        if paso["action"]["nombre"] == "buscar_normativa":
            for f in paso["observation"].get("fragmentos", []):
                fuentes[(f["norma"], f["articulo"])] = f
    if fuentes:
        print(f"\n  {NEGRITA}Fuentes consultadas:{FIN}")
        for f in fuentes.values():
            enlace = f" · {f['enlace']}" if f.get("enlace") else ""
            referencia = f.get("referencia") or f"artículo {f['articulo']}"
            fuente = f"{f['norma']}, {referencia} (distancia {f['distancia']}){enlace}"
            print(f"  {GRIS}- {envolver(fuente, 4)}{FIN}")


def procesar(texto: str, cliente) -> agente.Resultado | None:
    """Atiende un mensaje completo. Devuelve None si no era un reporte
    (en ese caso se responde como consulta de normativa)."""
    inicio = time.perf_counter()
    print(f"{GRIS}  Analizando…{FIN}")
    try:
        reporte = agente.extraer_reporte(texto, cliente=cliente)
    except agente.ErrorExtraccion as error:
        print(f"{ROJO}  No pude entender el mensaje tras varios intentos: {error}{FIN}")
        return None

    mostrar_reporte(reporte)
    if not reporte.es_reporte_valido:
        # No es un reporte: puede ser una duda sobre normas (RAG) o un tema ajeno.
        consulta = agente.responder_consulta(texto, cliente=cliente)
        mostrar_traza(consulta.traza)
        mostrar_consulta(consulta)
        return None  # una consulta nunca queda como "reporte pendiente"

    resultado = agente.atender(reporte, texto, cliente=cliente, inicio=inicio)
    mostrar_traza(resultado.traza)
    mostrar_resultado(resultado)
    return resultado


def main() -> None:
    os.system("")  # activa ANSI en Windows
    # La consola de Windows usa cp1252 por defecto y no puede imprimir "≥" ni "m³".
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8", errors="replace")
    if not bd.RUTA_BD.exists():
        print("No existe data/app.db. Ejecuta primero: python -m src.datos.generar")
        return
    try:
        cliente = agente.crear_cliente()
    except KeyError:
        print("Falta GEMINI_API_KEY en el archivo .env (ver README.md).")
        return
    encabezado()

    pendiente = ""  # texto acumulado cuando el agente pidio mas datos
    while True:
        etiqueta = "Vecino (respuesta)" if pendiente else "Vecino"
        try:
            linea = input(f"{NEGRITA}{etiqueta}>{FIN} ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if linea.lower() in ("salir", "exit", "q"):
            break
        if not linea:
            continue

        texto = f"{pendiente}\n{linea}" if pendiente else linea
        try:
            resultado = procesar(texto, cliente)
        except Exception as error:  # p. ej. limite de la API o sin red: no se cae la consola
            print(f"{ROJO}  Error al llamar al modelo: {error}{FIN}")
            resultado = None
        # Si el agente pidio datos (sin ticket), la siguiente linea completa este mismo reporte.
        pendiente = texto if resultado is not None and resultado.ticket_id is None else ""
        print(f"\n{GRIS}{'═' * ANCHO}{FIN}\n")


if __name__ == "__main__":
    main()
