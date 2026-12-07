"""POST /api/agente: el agente que encuentra una canción conversando con el usuario."""

import json
import logging
import os
import queue
import threading
from collections.abc import Iterator
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.app.agente.agente import atender, error_de_los_mensajes
from backend.app.agente.herramientas import ServicioMusiq
from backend.app.agente.modelo import ModeloDeLenguaje, ModeloGemini
from backend.app.agente.modelo_local import ModeloConRespaldo, ModeloOllama
from src.config import cargar_params

load_dotenv()
log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Agente"])


class Mensaje(BaseModel):
    rol: Literal["usuario", "agente"]
    texto: str


class Conversacion(BaseModel):
    mensajes: list[Mensaje]


class Paso(BaseModel, extra="allow"):
    tipo: str
    segundos: float


class RespuestaAgente(BaseModel):
    id: str
    ruta: str | None
    accion: Literal["responder", "pedir_informacion", "limite", "error"]
    respuesta: str
    herramientas: list[str]
    resultado: dict | None
    pasos: list[Paso]
    uso: dict | None = None  # llamadas al modelo y tokens de esta ejecución


def limites_del_agente() -> dict:
    return cargar_params()["agente"]


def crear_modelo() -> ModeloDeLenguaje | None:
    """Gemini si hay GEMINI_API_KEY; con `modelo_local.activo`, el modelo local de respaldo.

    Sin clave de Gemini y con el modelo local activo, se usa solo el local. Sin ninguno, None.
    """
    limites = limites_del_agente()
    local = limites.get("modelo_local") or {}
    ollama = (
        ModeloOllama(local["modelo"], local.get("url", "http://127.0.0.1:11434"),
                     local.get("timeout", 120))
        if local.get("activo") else None
    )
    clave = os.getenv("GEMINI_API_KEY")
    if not clave:
        return ollama
    gemini = ModeloGemini(
        limites["modelo"], clave, limites["timeout_modelo"], limites.get("modelos_respaldo", [])
    )
    return ModeloConRespaldo(gemini, ollama) if ollama else gemini


def modelo_del_agente(request: Request) -> ModeloDeLenguaje:
    modelo = getattr(request.app.state, "modelo_agente", None)
    if modelo is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "El agente no está configurado: falta GEMINI_API_KEY en el archivo .env "
            "(o activar modelo_local en params.yaml)",
        )
    return modelo


def servicio_del_agente() -> ServicioMusiq:
    limites = limites_del_agente()
    return ServicioMusiq(timeout=limites["timeout_servicio"], candidatas=limites["candidatas"])


@router.post("/agente", response_model=RespuestaAgente)
def conversar(
    conversacion: Conversacion,
    modelo: Annotated[ModeloDeLenguaje, Depends(modelo_del_agente)],
    servicio: Annotated[ServicioMusiq, Depends(servicio_del_agente)],
    limites: Annotated[dict, Depends(limites_del_agente)],
) -> dict:
    """Responde el último mensaje del usuario. El cliente envía la conversación completa."""
    mensajes = [m.model_dump() for m in conversacion.mensajes]
    if error := error_de_los_mensajes(mensajes, limites):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, error)
    return atender(mensajes, modelo, servicio, limites)


def _linea(evento: str, **datos) -> str:
    return json.dumps({"evento": evento, **datos}, ensure_ascii=False) + "\n"


def _eventos(mensajes, modelo, servicio, limites) -> Iterator[str]:
    """Corre el agente en otro hilo y entrega cada paso apenas ocurre."""
    cola: queue.Queue = queue.Queue()

    def avisar(paso: dict) -> None:
        cola.put(("paso", paso))

    def trabajar():
        try:
            cola.put(("fin", atender(mensajes, modelo, servicio, limites, al_paso=avisar)))
        except Exception:  # el cliente debe enterarse aunque algo falle
            log.exception("El agente falló en una ejecución en vivo")
            cola.put(("error", "El agente tuvo un error inesperado. Intenta de nuevo."))

    threading.Thread(target=trabajar, daemon=True).start()
    while True:
        tipo, datos = cola.get()
        if tipo == "paso":
            yield _linea("paso", paso=datos)
        elif tipo == "fin":
            yield _linea("fin", respuesta=RespuestaAgente.model_validate(datos).model_dump())
            return
        else:
            yield _linea("error", detalle=datos)
            return


@router.post("/agente/en-vivo")
def conversar_en_vivo(
    conversacion: Conversacion,
    modelo: Annotated[ModeloDeLenguaje, Depends(modelo_del_agente)],
    servicio: Annotated[ServicioMusiq, Depends(servicio_del_agente)],
    limites: Annotated[dict, Depends(limites_del_agente)],
) -> StreamingResponse:
    """Igual que POST /api/agente, pero envía cada paso apenas ocurre.

    Responde NDJSON (una línea JSON por evento):
    - {"evento": "paso", "paso": {...}} por cada paso del registro;
    - {"evento": "fin", "respuesta": {...}} con la misma respuesta de POST /api/agente;
    - {"evento": "error", "detalle": "..."} si algo falla sin respuesta.
    """
    mensajes = [m.model_dump() for m in conversacion.mensajes]
    if error := error_de_los_mensajes(mensajes, limites):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, error)
    return StreamingResponse(
        _eventos(mensajes, modelo, servicio, limites),
        media_type="application/x-ndjson",
        # Sin esto, algunos proxies juntan las líneas y se pierde el efecto en vivo.
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
