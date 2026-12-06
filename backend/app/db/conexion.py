"""Conexión a PostgreSQL con SQLAlchemy.

La URL se arma con las variables del archivo .env, las mismas que usa
docker-compose.yml, así la API y el contenedor siempre coinciden.
`DATABASE_URL` permite reemplazarla completa (por ejemplo en las pruebas).
"""

import os
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

load_dotenv()


def url_base_de_datos() -> str:
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    usuario = os.getenv("POSTGRES_USER", "identificador")
    clave = os.getenv("POSTGRES_PASSWORD", "")
    host = os.getenv("POSTGRES_HOST", "localhost")
    puerto = os.getenv("POSTGRES_PORT", "5433")
    nombre = os.getenv("POSTGRES_DB", "identificador")
    # psycopg (versión 3) es el driver de Postgres.
    return f"postgresql+psycopg://{usuario}:{clave}@{host}:{puerto}/{nombre}"


class Base(DeclarativeBase):
    pass


# pool_pre_ping descarta conexiones caídas (por ejemplo, si se reinició el
# contenedor) en vez de fallar en la primera consulta. Sin connect_timeout, con Docker
# apagado la API se quedaba esperando al arrancar en vez de seguir sin la base.
URL = url_base_de_datos()
engine = create_engine(
    URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5} if URL.startswith("postgresql") else {},
)
SesionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def obtener_sesion():
    """Dependencia de FastAPI: una sesión por petición, siempre se cierra."""
    sesion = SesionLocal()
    try:
        yield sesion
    finally:
        sesion.close()


# Uso en un endpoint:  def endpoint(db: SesionDB): ...
SesionDB = Annotated[Session, Depends(obtener_sesion)]


def crear_tablas() -> None:
    """Crea las tablas que falten. Se llama al iniciar la API."""
    from backend.app.db import modelos  # noqa: F401  (registra los modelos en Base)

    Base.metadata.create_all(engine)
