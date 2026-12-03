"""Comprueba la conexion con Gemini: `python -m src.ping` imprime `ok`."""

import os

from dotenv import load_dotenv
from google import genai


def main() -> None:
    load_dotenv()
    cliente = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    respuesta = cliente.models.generate_content(
        model=os.environ["GEMINI_MODEL"],
        contents="Responde solo con la palabra: ok",
    )
    print((respuesta.text or "").strip().lower())


if __name__ == "__main__":
    main()
