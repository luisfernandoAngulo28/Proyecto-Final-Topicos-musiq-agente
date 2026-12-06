"""Registro de cada ejecución del agente, para reproducir la demostración.

Cada pedido escribe una línea JSON en `agente.registro` de params.yaml: la ruta elegida,
las herramientas ejecutadas con sus argumentos y resultados, y los errores.
"""

import json
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from src.config import RAIZ


class Registro:
    def __init__(self, mensajes: list[dict]):
        self.id = uuid.uuid4().hex[:12]
        self.inicio = time.perf_counter()
        self.datos = {
            "id": self.id,
            "fecha": datetime.now(UTC).isoformat(timespec="seconds"),
            "entrada": mensajes,
            "pasos": [],
        }

    def paso(self, tipo: str, **detalle) -> None:
        """Un paso: router, herramienta, decision, error o respuesta."""
        segundos = round(time.perf_counter() - self.inicio, 2)
        self.datos["pasos"].append({"tipo": tipo, "segundos": segundos, **detalle})

    def cerrar(self, **final) -> dict:
        self.datos.update(final, segundos=round(time.perf_counter() - self.inicio, 2))
        return self.datos

    def guardar(self, ruta: str | Path) -> None:
        ruta = Path(ruta)
        if not ruta.is_absolute():
            ruta = RAIZ / ruta
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with ruta.open("a", encoding="utf-8") as archivo:
            archivo.write(json.dumps(self.datos, ensure_ascii=False) + "\n")
