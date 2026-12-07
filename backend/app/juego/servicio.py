"""Modo reto, XP, racha, misiones del día y clasificación.

El XP no se guarda aparte: se calcula con lo que ya está en la base (búsquedas, respuestas a
«¿Era esta?» y retos), así nunca se desincroniza.
"""

import random
import re
import unicodedata
from datetime import UTC, date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.db.modelos import Busqueda, Reto, Usuario
from backend.app.prediccion import Predictor

XP_BUSQUEDA = 10
XP_RESPUESTA = 5
XP_ACIERTO_RETO = 10
PREGUNTAS_POR_RETO = 10
OPCIONES = 4
# Los días de la racha y de las misiones se cuentan con la hora de Bolivia (UTC-4).
ZONA = timezone(timedelta(hours=-4))

MISIONES = (
    {"id": "identificar", "titulo": "Identifica 3 canciones", "meta": 3},
    {"id": "responder", "titulo": "Responde 3 «¿Era esta?»", "meta": 3},
    {"id": "reto", "titulo": "Completa un reto", "meta": 1},
)


# --- Modo reto ------------------------------------------------------------------------------

def _simple(texto: str) -> str:
    """Minúsculas, sin tildes ni signos: para comparar el título con el fragmento."""
    sin_tildes = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return " ".join(re.findall(r"[a-z0-9]+", sin_tildes))


def crear_reto(predictor: Predictor, rng: random.Random | None = None) -> list[dict]:
    """Preguntas del reto: un fragmento del catálogo y 4 canciones para elegir.

    Las opciones incorrectas son las canciones que el propio clasificador del primer parcial
    considera más parecidas al fragmento: las que más se confunden con la correcta.
    """
    rng = rng or random.Random()
    etiquetas = list(predictor.catalogo)
    preguntas = []
    for etiqueta in rng.sample(etiquetas, min(PREGUNTAS_POR_RETO, len(etiquetas))):
        correcta = predictor.catalogo[etiqueta]
        fragmentos = predictor.fragmentos_de(etiqueta)
        largos = [f for f in fragmentos if len(f.split()) >= 5] or fragmentos
        # Si el fragmento dice el título, la pregunta se responde sola: se evitan esos.
        sin_titulo = [f for f in largos if _simple(correcta["titulo"]) not in _simple(f)]
        fragmento = rng.choice(sin_titulo or largos)

        clave = (correcta["titulo"], correcta["artista"])
        opciones = [{"titulo": correcta["titulo"], "artista": correcta["artista"]}]
        for candidata in predictor.predecir(fragmento)["candidatas"]:
            par = (candidata["titulo"], candidata["artista"])
            if par != clave and par not in {(o["titulo"], o["artista"]) for o in opciones}:
                opciones.append({"titulo": candidata["titulo"], "artista": candidata["artista"]})
        # Si el clasificador dio pocas alternativas, se completan con canciones al azar.
        resto = [predictor.catalogo[e] for e in etiquetas if e != etiqueta]
        rng.shuffle(resto)
        for cancion in resto:
            if len(opciones) >= OPCIONES:
                break
            if (cancion["titulo"], cancion["artista"]) not in {
                (o["titulo"], o["artista"]) for o in opciones
            }:
                opciones.append({"titulo": cancion["titulo"], "artista": cancion["artista"]})
        opciones = opciones[:OPCIONES]
        rng.shuffle(opciones)
        indice = next(
            i for i, o in enumerate(opciones) if (o["titulo"], o["artista"]) == clave
        )
        preguntas.append({"fragmento": fragmento, "opciones": opciones, "correcta": indice})
    return preguntas


def guardar_reto(db: Session, usuario: Usuario, aciertos: int, total: int) -> Reto:
    reto = Reto(
        usuario_id=usuario.id, aciertos=aciertos, total=total, xp=aciertos * XP_ACIERTO_RETO
    )
    db.add(reto)
    db.commit()
    db.refresh(reto)
    return reto


# --- XP, racha y misiones -------------------------------------------------------------------

def _dia(momento: datetime) -> date:
    # SQLite (las pruebas) devuelve fechas sin zona: están en UTC.
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=UTC)
    return momento.astimezone(ZONA).date()


def xp_de(db: Session, usuario_id: int) -> int:
    busquedas = db.scalar(select(func.count()).where(Busqueda.usuario_id == usuario_id))
    respuestas = db.scalar(
        select(func.count(Busqueda.respuesta)).where(Busqueda.usuario_id == usuario_id)
    )
    retos = db.scalar(
        select(func.coalesce(func.sum(Reto.xp), 0)).where(Reto.usuario_id == usuario_id)
    )
    return busquedas * XP_BUSQUEDA + respuestas * XP_RESPUESTA + retos


def racha(dias_activos: set[date], hoy: date) -> int:
    """Días seguidos con actividad. Si hoy todavía no hubo, la racha de ayer sigue viva."""
    dia = hoy if hoy in dias_activos else hoy - timedelta(days=1)
    seguidos = 0
    while dia in dias_activos:
        seguidos += 1
        dia -= timedelta(days=1)
    return seguidos


def progreso(db: Session, usuario: Usuario, ahora: datetime | None = None) -> dict:
    hoy = _dia(ahora or datetime.now(UTC))
    busquedas = db.scalars(
        select(Busqueda.creado_en).where(Busqueda.usuario_id == usuario.id)
    ).all()
    respondidas = db.scalars(
        select(Busqueda.respondida_en).where(
            Busqueda.usuario_id == usuario.id, Busqueda.respondida_en.is_not(None)
        )
    ).all()
    retos = db.scalars(select(Reto.creado_en).where(Reto.usuario_id == usuario.id)).all()

    activos = {_dia(m) for m in [*busquedas, *respondidas, *retos]}
    de_hoy = {
        "identificar": sum(_dia(m) == hoy for m in busquedas),
        "responder": sum(_dia(m) == hoy for m in respondidas),
        "reto": sum(_dia(m) == hoy for m in retos),
    }
    misiones = [
        {**m, "actual": min(de_hoy[m["id"]], m["meta"]), "completa": de_hoy[m["id"]] >= m["meta"]}
        for m in MISIONES
    ]
    return {
        "xp": xp_de(db, usuario.id),
        "racha": racha(activos, hoy),
        "activo_hoy": hoy in activos,
        "misiones": misiones,
    }


# --- Clasificación --------------------------------------------------------------------------

def nombre_publico(nombre: str) -> str:
    """«Fernando Angulo» → «Fernando A.»: la tabla es pública y no muestra apellidos."""
    partes = nombre.split()
    if len(partes) < 2:
        return nombre
    return f"{partes[0]} {partes[1][0].upper()}."


def clasificacion(db: Session, limite: int = 10, usuario: Usuario | None = None) -> dict:
    busquedas = dict(
        db.execute(
            select(Busqueda.usuario_id, func.count())
            .where(Busqueda.usuario_id.is_not(None))
            .group_by(Busqueda.usuario_id)
        ).all()
    )
    respuestas = dict(
        db.execute(
            select(Busqueda.usuario_id, func.count(Busqueda.respuesta))
            .where(Busqueda.usuario_id.is_not(None))
            .group_by(Busqueda.usuario_id)
        ).all()
    )
    retos = dict(
        db.execute(select(Reto.usuario_id, func.sum(Reto.xp)).group_by(Reto.usuario_id)).all()
    )
    ids = set(busquedas) | set(retos)
    if not ids:
        return {"usuarios": [], "mi_posicion": None}
    nombres = dict(db.execute(select(Usuario.id, Usuario.nombre).where(Usuario.id.in_(ids))).all())
    filas = sorted(
        (
            {
                "id": uid,
                "nombre": nombre_publico(nombres[uid]),
                "xp": busquedas.get(uid, 0) * XP_BUSQUEDA
                + respuestas.get(uid, 0) * XP_RESPUESTA
                + int(retos.get(uid) or 0),
            }
            for uid in ids
        ),
        key=lambda f: (-f["xp"], f["nombre"]),
    )
    mi_posicion = next(
        (i + 1 for i, f in enumerate(filas) if usuario and f["id"] == usuario.id), None
    )
    return {
        "usuarios": [
            {
                "posicion": i + 1,
                "nombre": f["nombre"],
                "xp": f["xp"],
                "soy_yo": bool(usuario and f["id"] == usuario.id),
            }
            for i, f in enumerate(filas[:limite])
        ],
        "mi_posicion": mi_posicion,
    }
