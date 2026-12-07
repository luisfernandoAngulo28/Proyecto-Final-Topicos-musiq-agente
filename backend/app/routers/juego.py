"""Modo reto, progreso (XP, racha y misiones) y clasificación."""

from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field, model_validator

from backend.app.auth.dependencias import UsuarioActual, UsuarioOpcional
from backend.app.db.conexion import SesionDB
from backend.app.juego import servicio
from backend.app.prediccion import PredictorCargado

router = APIRouter(prefix="/api", tags=["Juego"])


class Opcion(BaseModel):
    titulo: str
    artista: str


class Pregunta(BaseModel):
    fragmento: str
    opciones: list[Opcion]
    correcta: int


class RetoNuevo(BaseModel):
    preguntas: list[Pregunta]
    xp_por_acierto: int


class RetoTerminado(BaseModel):
    aciertos: int = Field(ge=0, le=20)
    total: int = Field(ge=1, le=20)

    @model_validator(mode="after")
    def aciertos_no_superan_el_total(self):
        if self.aciertos > self.total:
            raise ValueError("Los aciertos no pueden superar el total de preguntas")
        return self


class RetoGuardado(BaseModel):
    xp: int
    guardado: bool


class Mision(BaseModel):
    id: str
    titulo: str
    meta: int
    actual: int
    completa: bool


class Progreso(BaseModel):
    xp: int
    racha: int
    activo_hoy: bool
    misiones: list[Mision]


class Posicion(BaseModel):
    posicion: int
    nombre: str
    xp: int
    soy_yo: bool


class Clasificacion(BaseModel):
    usuarios: list[Posicion]
    mi_posicion: int | None


@router.get("/reto", response_model=RetoNuevo)
def nuevo_reto(predictor: PredictorCargado) -> dict:
    """10 fragmentos del catálogo, cada uno con 4 canciones para elegir."""
    return {
        "preguntas": servicio.crear_reto(predictor),
        "xp_por_acierto": servicio.XP_ACIERTO_RETO,
    }


@router.post("/retos", response_model=RetoGuardado)
def terminar_reto(datos: RetoTerminado, usuario: UsuarioOpcional, db: SesionDB) -> dict:
    """Guarda el resultado del reto. Sin cuenta se puede jugar, pero el XP no se guarda."""
    xp = datos.aciertos * servicio.XP_ACIERTO_RETO
    if usuario is None:
        return {"xp": xp, "guardado": False}
    servicio.guardar_reto(db, usuario, datos.aciertos, datos.total)
    return {"xp": xp, "guardado": True}


@router.get("/progreso", response_model=Progreso)
def ver_progreso(usuario: UsuarioActual, db: SesionDB) -> dict:
    """XP total, días seguidos con actividad y misiones del día."""
    return servicio.progreso(db, usuario)


@router.get("/clasificacion", response_model=Clasificacion)
def ver_clasificacion(
    usuario: UsuarioOpcional,
    db: SesionDB,
    limite: Annotated[int, Query(ge=1, le=50)] = 10,
) -> dict:
    """Usuarios con más XP. Muestra solo el nombre y la inicial del apellido."""
    return servicio.clasificacion(db, limite, usuario)
