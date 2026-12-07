"""Modo reto, XP, racha, misiones y clasificación, con el modelo provisional y SQLite."""

import random
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from backend.app.db.modelos import Busqueda, Reto, Usuario
from backend.app.juego import servicio
from backend.app.main import app
from backend.app.prediccion import Predictor
from src.modelo_provisional import entrenar_provisional
from src.pipeline import guardar


@pytest.fixture(scope="module")
def ruta_modelo(tmp_path_factory):
    return guardar(entrenar_provisional(), tmp_path_factory.mktemp("modelo") / "model.joblib")


@pytest.fixture
def cliente(monkeypatch, ruta_modelo):
    monkeypatch.setenv("MODELO_PATH", str(ruta_modelo))
    with TestClient(app) as c:
        yield c


def crear_cuenta(cliente, nombre="Fernando Angulo", correo="fernando@ejemplo.com"):
    datos = cliente.post(
        "/api/auth/registro",
        json={"nombre": nombre, "correo": correo, "contrasena": "clave-segura-1"},
    ).json()
    return datos["usuario"]["id"], {"Authorization": f"Bearer {datos['access_token']}"}


def buscar(cliente, cabecera, texto="guardé tu risa en una caja azul"):
    return cliente.post("/api/predict", json={"texto": texto}, headers=cabecera).json()


# --- Modo reto ------------------------------------------------------------------------------

def test_el_reto_trae_una_pregunta_por_cancion_con_cuatro_opciones(cliente):
    datos = cliente.get("/api/reto").json()
    preguntas = datos["preguntas"]
    assert len(preguntas) == 6  # el modelo provisional tiene 6 canciones
    assert datos["xp_por_acierto"] == servicio.XP_ACIERTO_RETO
    for pregunta in preguntas:
        opciones = [(o["titulo"], o["artista"]) for o in pregunta["opciones"]]
        assert len(opciones) == 4
        assert len(set(opciones)) == 4
        assert 0 <= pregunta["correcta"] < 4


def test_la_respuesta_correcta_es_la_cancion_del_fragmento(ruta_modelo):
    predictor = Predictor.cargar(ruta_modelo, 0.3)
    for pregunta in servicio.crear_reto(predictor, random.Random(7)):
        correcta = pregunta["opciones"][pregunta["correcta"]]
        etiqueta = next(
            e for e, c in predictor.catalogo.items()
            if (c["titulo"], c["artista"]) == (correcta["titulo"], correcta["artista"])
        )
        assert pregunta["fragmento"] in predictor.fragmentos_de(etiqueta)


def test_las_opciones_incorrectas_son_las_que_el_clasificador_confunde(ruta_modelo):
    predictor = Predictor.cargar(ruta_modelo, 0.3)
    pregunta = servicio.crear_reto(predictor, random.Random(1))[0]
    candidatas = predictor.predecir(pregunta["fragmento"])["candidatas"]
    mas_parecidas = {(c["titulo"], c["artista"]) for c in candidatas[:4]}
    opciones = {(o["titulo"], o["artista"]) for o in pregunta["opciones"]}
    assert len(opciones & mas_parecidas) >= 3


def test_el_reto_evita_fragmentos_que_dicen_el_titulo(ruta_modelo):
    predictor = Predictor.cargar(ruta_modelo, 0.3)
    for pregunta in servicio.crear_reto(predictor, random.Random(3)):
        titulo = pregunta["opciones"][pregunta["correcta"]]["titulo"]
        etiqueta = next(e for e, c in predictor.catalogo.items() if c["titulo"] == titulo)
        sin_titulo = [
            f for f in predictor.fragmentos_de(etiqueta)
            if servicio._simple(titulo) not in servicio._simple(f)
        ]
        if sin_titulo:
            assert servicio._simple(titulo) not in servicio._simple(pregunta["fragmento"])


def test_sin_modelo_el_reto_responde_503(monkeypatch, tmp_path):
    monkeypatch.setenv("MODELO_PATH", str(tmp_path / "no-existe.joblib"))
    with TestClient(app) as c:
        assert c.get("/api/reto").status_code == 503


def test_reto_sin_cuenta_calcula_el_xp_pero_no_lo_guarda(cliente):
    datos = cliente.post("/api/retos", json={"aciertos": 7, "total": 10}).json()
    assert datos == {"xp": 70, "guardado": False}


def test_reto_con_cuenta_se_guarda(cliente):
    _, cabecera = crear_cuenta(cliente)
    datos = cliente.post("/api/retos", json={"aciertos": 4, "total": 6}, headers=cabecera).json()
    assert datos == {"xp": 40, "guardado": True}
    assert cliente.get("/api/progreso", headers=cabecera).json()["xp"] == 40


@pytest.mark.parametrize("cuerpo", [
    {"aciertos": 11, "total": 10},
    {"aciertos": -1, "total": 10},
    {"aciertos": 0, "total": 0},
    {"aciertos": 30, "total": 30},
])
def test_reto_rechaza_resultados_imposibles(cliente, cuerpo):
    assert cliente.post("/api/retos", json=cuerpo).status_code == 422


# --- XP, racha y misiones -------------------------------------------------------------------

def test_progreso_requiere_cuenta(cliente):
    assert cliente.get("/api/progreso").status_code == 401


def test_progreso_de_una_cuenta_nueva(cliente):
    _, cabecera = crear_cuenta(cliente)
    datos = cliente.get("/api/progreso", headers=cabecera).json()
    assert datos["xp"] == 0
    assert datos["racha"] == 0
    assert datos["activo_hoy"] is False
    assert [m["id"] for m in datos["misiones"]] == ["identificar", "responder", "reto"]
    assert not any(m["completa"] for m in datos["misiones"])


def test_buscar_y_responder_suman_xp_y_avanzan_las_misiones(cliente):
    _, cabecera = crear_cuenta(cliente)
    ids = [buscar(cliente, cabecera)["busqueda_id"] for _ in range(3)]
    cliente.put(f"/api/historial/{ids[0]}/respuesta", json={"era_esta": True}, headers=cabecera)
    datos = cliente.get("/api/progreso", headers=cabecera).json()
    assert datos["xp"] == 3 * servicio.XP_BUSQUEDA + servicio.XP_RESPUESTA
    assert datos["racha"] == 1
    assert datos["activo_hoy"] is True
    misiones = {m["id"]: m for m in datos["misiones"]}
    assert misiones["identificar"] == {
        "id": "identificar", "titulo": "Identifica 3 canciones", "meta": 3,
        "actual": 3, "completa": True,
    }
    assert (misiones["responder"]["actual"], misiones["responder"]["completa"]) == (1, False)


def test_las_misiones_solo_cuentan_lo_de_hoy(sesiones):
    with sesiones() as db:
        usuario = Usuario(nombre="Ana", correo="ana@ejemplo.com", contrasena_hash="x")
        db.add(usuario)
        db.commit()
        ayer = datetime.now(UTC) - timedelta(days=1)
        db.add(Reto(usuario_id=usuario.id, aciertos=5, total=10, xp=50, creado_en=ayer))
        db.commit()
        datos = servicio.progreso(db, usuario)
    assert datos["xp"] == 50
    assert datos["racha"] == 1  # ayer cuenta: la racha sigue viva hasta que termine hoy
    assert datos["activo_hoy"] is False
    assert {m["id"]: m["actual"] for m in datos["misiones"]}["reto"] == 0


def test_racha_cuenta_dias_seguidos():
    hoy = date(2026, 12, 6)
    dias = {hoy, hoy - timedelta(days=1), hoy - timedelta(days=2), hoy - timedelta(days=4)}
    assert servicio.racha(dias, hoy) == 3


def test_racha_sigue_viva_si_hoy_todavia_no_hubo_actividad():
    hoy = date(2026, 12, 6)
    assert servicio.racha({hoy - timedelta(days=1), hoy - timedelta(days=2)}, hoy) == 2


def test_racha_se_corta_si_ayer_no_hubo_actividad():
    hoy = date(2026, 12, 6)
    assert servicio.racha({hoy - timedelta(days=2)}, hoy) == 0


def test_el_dia_se_cuenta_con_la_hora_de_bolivia():
    # 02:00 UTC del 7 de diciembre son las 22:00 del 6 en Bolivia.
    assert servicio._dia(datetime(2026, 12, 7, 2, 0, tzinfo=UTC)) == date(2026, 12, 6)


# --- Clasificación --------------------------------------------------------------------------

def test_clasificacion_ordena_por_xp_y_oculta_el_apellido(cliente, sesiones):
    uid_a, cabecera_a = crear_cuenta(cliente, "Ana Pérez", "ana@ejemplo.com")
    _, cabecera_b = crear_cuenta(cliente, "Bruno Díaz", "bruno@ejemplo.com")
    buscar(cliente, cabecera_a)
    cliente.post("/api/retos", json={"aciertos": 3, "total": 10}, headers=cabecera_b)

    datos = cliente.get("/api/clasificacion", headers=cabecera_a).json()
    assert [(u["nombre"], u["xp"]) for u in datos["usuarios"]] == [
        ("Bruno D.", 30), ("Ana P.", 10),
    ]
    assert [u["soy_yo"] for u in datos["usuarios"]] == [False, True]
    assert datos["mi_posicion"] == 2
    with sesiones() as db:
        assert db.get(Usuario, uid_a).correo == "ana@ejemplo.com"


def test_clasificacion_sin_cuenta_y_sin_datos(cliente):
    assert cliente.get("/api/clasificacion").json() == {"usuarios": [], "mi_posicion": None}


def test_las_busquedas_sin_cuenta_no_entran_en_la_clasificacion(cliente, sesiones):
    buscar(cliente, {})
    with sesiones() as db:
        assert db.query(Busqueda).count() == 1
    assert cliente.get("/api/clasificacion").json()["usuarios"] == []


def test_nombre_publico():
    assert servicio.nombre_publico("Luis Fernando Angulo") == "Luis F."
    assert servicio.nombre_publico("Fernando") == "Fernando"
