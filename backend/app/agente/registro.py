"""Registro de cada ejecución del agente, para reproducir la demostración.

Cada pedido escribe una línea JSON en `agente.registro` de params.yaml: la ruta elegida,
las herramientas ejecutadas con sus argumentos y resultados, y los errores.
"""

import json
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from src.config import RAIZ


class Registro:
    def __init__(self, mensajes: list[dict], al_paso: Callable[[dict], None] | None = None):
        self.id = uuid.uuid4().hex[:12]
        # Para mostrar los pasos en vivo: se llama con cada paso apenas ocurre.
        self.al_paso = al_paso
        # Llamadas al modelo en esta ejecución: el router y cada turno del especialista.
        self.llamadas_modelo = 0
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
        paso = {"tipo": tipo, "segundos": segundos, **detalle}
        self.datos["pasos"].append(paso)
        if self.al_paso:
            self.al_paso(paso)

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
