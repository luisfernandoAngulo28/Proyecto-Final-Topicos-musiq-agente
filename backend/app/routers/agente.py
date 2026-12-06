"""POST /api/agente: el agente que encuentra una canción conversando con el usuario."""

import os
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from backend.app.agente.agente import atender, error_de_los_mensajes
from backend.app.agente.herramientas import ServicioMusiq
from backend.app.agente.modelo import ModeloDeLenguaje, ModeloGemini
from src.config import cargar_params

load_dotenv()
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


def limites_del_agente() -> dict:
    return cargar_params()["agente"]


def crear_modelo() -> ModeloGemini | None:
    """Gemini si hay GEMINI_API_KEY en el entorno o en .env; si no, None."""
    clave = os.getenv("GEMINI_API_KEY")
    if not clave:
        return None
    limites = limites_del_agente()
    return ModeloGemini(
        limites["modelo"], clave, limites["timeout_modelo"], limites.get("modelos_respaldo", [])
    )


def modelo_del_agente(request: Request) -> ModeloDeLenguaje:
    modelo = getattr(request.app.state, "modelo_agente", None)
    if modelo is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "El agente no está configurado: falta GEMINI_API_KEY en el archivo .env",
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
