"""Tablas de la base de datos.

- usuarios: cuentas para guardar el historial (buscar no necesita cuenta).
- retos: cada partida del modo reto («¿Qué canción es?») con sus aciertos y su XP.
- busquedas: cada fragmento buscado con su resultado. La respuesta a
  "¿Era esta?" vive en la misma fila (respuesta = True / False / NULL), porque
  siempre es una por búsqueda; así el historial sale con una sola consulta.

Por derechos de autor no se guarda la letra de las canciones, solo el
fragmento que escribió el usuario y la frase del catálogo que coincidió.
"""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.conexion import Base

# JSONB en Postgres (se puede indexar y consultar); JSON en SQLite para las pruebas.
JSONFlexible = JSON().with_variant(JSONB(), "postgresql")

ORIGENES = ("texto", "voz", "archivo")


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    correo: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    # Nunca la contraseña en texto plano: solo el hash (bcrypt, en el paso de login).
    contrasena_hash: Mapped[str] = mapped_column(String(255))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    busquedas: Mapped[list["Busqueda"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )
    retos: Mapped[list["Reto"]] = relationship(cascade="all, delete-orphan")


class Busqueda(Base):
    __tablename__ = "busquedas"
    __table_args__ = (
        CheckConstraint(f"origen IN {ORIGENES}", name="ck_busquedas_origen"),
        CheckConstraint("probabilidad BETWEEN 0 AND 1", name="ck_busquedas_probabilidad"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # NULL cuando busca alguien sin cuenta: igual sirve para las métricas.
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    fragmento: Mapped[str] = mapped_column(Text)
    origen: Mapped[str] = mapped_column(String(10), default="texto")

    # Resultado del modelo (la canción más probable).
    titulo: Mapped[str] = mapped_column(String(200))
    artista: Mapped[str] = mapped_column(String(200))
    probabilidad: Mapped[float] = mapped_column(Float)
    frase: Mapped[str | None] = mapped_column(Text)
    # Las 5 candidatas, igual que en /api/predict: [{"titulo", "artista", "probabilidad"}, ...]
    candidatas: Mapped[list] = mapped_column(JSONFlexible, default=list)
    modelo: Mapped[str] = mapped_column(String(30))  # "knn" o "naive_bayes"

    # "¿Era esta?": True = acertó, False = no era, NULL = sin responder.
    respuesta: Mapped[bool | None] = mapped_column()
    respondida_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    usuario: Mapped[Usuario | None] = relationship(back_populates="busquedas")


class Reto(Base):
    """Una partida terminada del modo reto. Solo se guardan las de usuarios con cuenta."""

    __tablename__ = "retos"
    __table_args__ = (
        CheckConstraint("aciertos BETWEEN 0 AND total", name="ck_retos_aciertos"),
        CheckConstraint("total BETWEEN 1 AND 20", name="ck_retos_total"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    aciertos: Mapped[int] = mapped_column()
    total: Mapped[int] = mapped_column()
    xp: Mapped[int] = mapped_column()
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
