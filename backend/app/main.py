"""Aplicación FastAPI: CORS, /api/health y documentación Swagger en /api/docs.

Se levanta desde la raíz del repositorio con:
    uvicorn backend.app.main:app --reload
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from backend.app.db.conexion import crear_tablas
from backend.app.prediccion import Predictor
from backend.app.routers import agente, auth, catalogo, historial, juego, metrics, predict
from src.config import cargar_params
from src.pipeline import MODELO_PATH

VERSION = "0.1.0"
log = logging.getLogger(__name__)

# Orígenes del frontend separados por comas; por defecto el servidor de Vite.
CORS_ORIGINS = [
    origen.strip()
    for origen in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origen.strip()
]


def cargar_predictor() -> Predictor | None:
    ruta = Path(os.getenv("MODELO_PATH", MODELO_PATH))
    if not ruta.exists():
        # La API arranca igual; /api/predict responde 503 hasta que haya modelo.
        log.warning("No se encontró el modelo en %s", ruta)
        return None
    api = cargar_params()["api"]
    return Predictor.cargar(ruta, api["umbral_confianza_baja"], api["umbral_parecido"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.predictor = cargar_predictor()
    # El agente es opcional: sin GEMINI_API_KEY, /api/agente responde 503 y lo demás funciona.
    app.state.modelo_agente = agente.crear_modelo()
    try:
        crear_tablas()
    except SQLAlchemyError:
        # La API arranca igual: buscar no necesita la base de datos.
        log.exception("No se pudo conectar a PostgreSQL (¿docker compose up -d?)")
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Identificador de canciones",
    description="Identifica una canción en español a partir de un fragmento de su letra.",
    version=VERSION,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(predict.router)
app.include_router(catalogo.router)
app.include_router(metrics.router)
app.include_router(auth.router)
app.include_router(historial.router)
app.include_router(agente.router)
app.include_router(juego.router)


@app.exception_handler(SQLAlchemyError)
def base_de_datos_no_disponible(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    """Cuentas e historial necesitan la base: un mensaje claro en vez de un error 500."""
    log.error("Error de base de datos en %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": "La base de datos no está disponible, intenta más tarde"},
    )


class Estado(BaseModel):
    estado: str
    version: str
    modelo: str | None
    entrenado_en: str | None
    canciones: int


@app.get("/api/health", tags=["estado"], response_model=Estado)
def health(request: Request) -> dict:
    """Estado del servicio y del modelo cargado."""
    predictor = getattr(request.app.state, "predictor", None)
    return {
        "estado": "ok",
        "version": VERSION,
        "modelo": predictor.nombre if predictor else None,
        "entrenado_en": predictor.entrenado_en if predictor else None,
        "canciones": len(predictor.catalogo) if predictor else 0,
    }
