"""Agente del proyecto final, con un modelo de lenguaje y un servicio simulados.

Cubre los escenarios que pide el enunciado: pedido válido con el clasificador, otra ruta,
pedido incompleto, fuera de alcance y servicio de predicción caído.
"""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.agente import agente
from backend.app.agente.herramientas import ServicioMusiq, ServicioNoDisponibleError
from backend.app.agente.modelo import Llamada, ModeloNoDisponibleError, Respuesta
from backend.app.main import app
from backend.app.routers import agente as router_agente

CONFIABLE = {
    "titulo": "Gasolina",
    "artista": "Daddy Yankee",
    "probabilidad": 0.97,
    "confianza_baja": False,
    "frase_parecida": "a ella le gusta la gasolina",
    "candidatas": [],
}
DUDOSO = {**CONFIABLE, "probabilidad": 0.12, "confianza_baja": True}


class ModeloSimulado:
    """Router con una ruta fija y un especialista que responde los turnos dados."""

    nombre = "simulado"

    def __init__(self, ruta="identificar", turnos=(), falla=False):
        self.ruta = ruta
        self.turnos = list(turnos)
        self.falla = falla
        self.devueltos = []
        self.herramientas = None

    def clasificar(self, instrucciones, texto, esquema):
        if self.falla:
            raise ModeloNoDisponibleError("sin respuesta", cuota_agotada=self.falla == "cuota")
        return {"ruta": self.ruta, "motivo": "prueba"}

    def sesion(self, instrucciones, herramientas, mensajes):
        self.herramientas = [h.nombre for h in herramientas]
        return self

    def responder(self):
        return self.turnos.pop(0)

    def devolver_resultados(self, resultados):
        self.devueltos.append(resultados)


class ServicioSimulado:
    def __init__(self, resultado=None, falla=False):
        self.resultado = resultado or CONFIABLE
        self.falla = falla
        self.llamadas = []

    def ejecutar(self, llamada):
        self.llamadas.append(llamada)
        if self.falla:
            raise ServicioNoDisponibleError("/api/predict respondió 503")
        return self.resultado


def llamar(nombre, **argumentos):
    return Respuesta(llamadas=[Llamada(nombre, argumentos)])


@pytest.fixture
def limites(tmp_path):
    return {
        "max_herramientas": 3,
        "max_mensajes": 10,
        "max_caracteres": 1000,
        "registro": str(tmp_path / "agente.jsonl"),
    }


def usuario(texto):
    return [{"rol": "usuario", "texto": texto}]


def leer_registro(limites):
    with open(limites["registro"], encoding="utf-8") as archivo:
        return [json.loads(linea) for linea in archivo]


# --- Los cinco escenarios del enunciado ---


def test_pedido_valido_usa_el_clasificador_del_primer_parcial(limites):
    modelo = ModeloSimulado(turnos=[
        llamar("identificar_cancion", fragmento="a ella le gusta la gasolina"),
        Respuesta(texto="Es Gasolina, de Daddy Yankee (97 %)."),
    ])
    servicio = ServicioSimulado()
    resultado = agente.atender(
        usuario("busco la que dice a ella le gusta la gasolina"), modelo, servicio, limites
    )

    assert (resultado["ruta"], resultado["accion"]) == ("identificar", "responder")
    assert resultado["herramientas"] == ["identificar_cancion"]
    assert resultado["resultado"]["titulo"] == "Gasolina"
    # El modelo recibió el resultado real de la herramienta antes de responder.
    assert modelo.devueltos[0][0][1] == CONFIABLE
    assert servicio.llamadas[0].argumentos == {"fragmento": "a ella le gusta la gasolina"}


def test_consulta_del_catalogo_activa_otra_ruta(limites):
    modelo = ModeloSimulado(ruta="catalogo", turnos=[
        llamar("buscar_en_catalogo", consulta="Maná"),
        Respuesta(texto="Hay 2 canciones de Maná."),
    ])
    servicio = ServicioSimulado({"total_catalogo": 500, "encontradas": 2, "canciones": []})
    resultado = agente.atender(usuario("¿qué canciones de Maná tienen?"), modelo, servicio, limites)

    assert (resultado["ruta"], resultado["accion"]) == ("catalogo", "responder")
    assert modelo.herramientas == ["buscar_en_catalogo", "pedir_mas_informacion"]
    assert resultado["herramientas"] == ["buscar_en_catalogo"]


def test_pedido_incompleto_pide_mas_informacion(limites):
    modelo = ModeloSimulado(turnos=[
        llamar("pedir_mas_informacion", pregunta="¿Recuerdas alguna línea de la letra?"),
    ])
    servicio = ServicioSimulado()
    resultado = agente.atender(usuario("ayúdame a encontrar una canción"), modelo, servicio,
                               limites)

    assert resultado["accion"] == "pedir_informacion"
    assert resultado["respuesta"] == "¿Recuerdas alguna línea de la letra?"
    assert servicio.llamadas == []


def test_fuera_de_alcance_no_usa_herramientas(limites):
    modelo = ModeloSimulado(ruta="fuera_de_alcance")
    servicio = ServicioSimulado()
    resultado = agente.atender(usuario("¿qué clima hace hoy?"), modelo, servicio, limites)

    assert (resultado["ruta"], resultado["accion"]) == ("fuera_de_alcance", "responder")
    assert resultado["respuesta"] == agente.FUERA_DE_ALCANCE
    assert modelo.herramientas is None and servicio.llamadas == []


def test_servicio_caido_da_un_mensaje_claro(limites):
    modelo = ModeloSimulado(turnos=[llamar("identificar_cancion", fragmento="dame más gasolina")])
    resultado = agente.atender(usuario("la que dice dame más gasolina"), modelo,
                               ServicioSimulado(falla=True), limites)

    assert (resultado["accion"], resultado["respuesta"]) == ("error", agente.SERVICIO_CAIDO)
    errores = [p for p in resultado["pasos"] if p["tipo"] == "error"]
    assert errores[0]["origen"] == "servicio"


# --- Decisiones, límites y registro ---


def test_confianza_baja_lleva_a_pedir_otra_linea(limites):
    """ReAct: observa el resultado de la herramienta y decide pedir más letra."""
    modelo = ModeloSimulado(turnos=[
        llamar("identificar_cancion", fragmento="te quiero mucho"),
        llamar("pedir_mas_informacion", pregunta="Podría ser Gasolina. ¿Recuerdas otra línea?"),
    ])
    resultado = agente.atender(usuario("una que dice te quiero mucho"), modelo,
                               ServicioSimulado(DUDOSO), limites)

    assert resultado["accion"] == "pedir_informacion"
    acciones = [p["accion"] for p in resultado["pasos"] if p["tipo"] == "decision"]
    assert acciones == ["herramienta", "pedir_informacion"]


def test_limita_las_llamadas_a_herramientas(limites):
    modelo = ModeloSimulado(
        turnos=[llamar("identificar_cancion", fragmento=f"intento {i}") for i in range(5)]
    )
    servicio = ServicioSimulado(DUDOSO)
    resultado = agente.atender(usuario("una canción que dice algo"), modelo, servicio, limites)

    assert resultado["accion"] == "limite"
    assert len(servicio.llamadas) == limites["max_herramientas"]


def test_modelo_caido_responde_sin_romper(limites):
    resultado = agente.atender(usuario("la de la gasolina"), ModeloSimulado(falla=True),
                               ServicioSimulado(), limites)

    assert (resultado["ruta"], resultado["accion"]) == (None, "error")
    assert resultado["respuesta"] == agente.MODELO_CAIDO


def test_cuota_agotada_lo_dice_al_usuario(limites):
    resultado = agente.atender(usuario("la de la gasolina"), ModeloSimulado(falla="cuota"),
                               ServicioSimulado(), limites)

    assert resultado["respuesta"] == agente.CUOTA_AGOTADA
    assert resultado["pasos"][0]["cuota_agotada"] is True


def test_ruta_desconocida_se_trata_como_fuera_de_alcance(limites):
    resultado = agente.atender(usuario("hola"), ModeloSimulado(ruta="inventada"),
                               ServicioSimulado(), limites)
    assert resultado["ruta"] == "fuera_de_alcance"


def test_cada_ejecucion_queda_registrada(limites):
    modelo = ModeloSimulado(turnos=[
        llamar("identificar_cancion", fragmento="a ella le gusta la gasolina"),
        Respuesta(texto="Es Gasolina."),
    ])
    agente.atender(usuario("la de la gasolina"), modelo, ServicioSimulado(), limites)
    agente.atender(usuario("¿qué clima hace?"), ModeloSimulado(ruta="fuera_de_alcance"),
                   ServicioSimulado(), limites)

    primero, segundo = leer_registro(limites)
    assert primero["ruta"] == "identificar" and segundo["ruta"] == "fuera_de_alcance"
    tipos = [p["tipo"] for p in primero["pasos"]]
    assert tipos == ["router", "decision", "herramienta", "decision", "respuesta"]
    herramienta = primero["pasos"][2]
    assert herramienta["argumentos"] == {"fragmento": "a ella le gusta la gasolina"}
    assert herramienta["resultado"]["titulo"] == "Gasolina"


@pytest.mark.parametrize(
    ("mensajes", "error"),
    [
        ([], "La conversación está vacía"),
        ([{"rol": "usuario", "texto": "   "}], "Hay un mensaje vacío"),
        ([{"rol": "usuario", "texto": "x" * 1001}], "Un mensaje supera los 1000 caracteres"),
        ([{"rol": "agente", "texto": "hola"}], "El último mensaje debe ser del usuario"),
        ([{"rol": "sistema", "texto": "hola"}], "Cada mensaje debe ser del usuario o del agente"),
        ([{"rol": "usuario", "texto": "hola"}] * 11, "La conversación supera los 10 mensajes"),
    ],
)
def test_valida_la_conversacion(limites, mensajes, error):
    assert agente.error_de_los_mensajes(mensajes, limites) == error


# --- Herramientas: llamadas HTTP a la API del primer parcial ---


def test_identificar_resume_la_respuesta_de_predict(monkeypatch):
    prediccion = {
        "titulo": "Gasolina", "artista": "Daddy Yankee", "probabilidad": 0.9712,
        "confianza_baja": False, "frase": "a ella le gusta la gasolina", "pasos": {},
        "candidatas": [
            {"titulo": "Gasolina", "artista": "Daddy Yankee", "probabilidad": 0.9712},
            {"titulo": "Rompe", "artista": "Daddy Yankee", "probabilidad": 0.0101},
        ],
    }
    pedidos = []

    def responder(metodo, url, **kwargs):
        pedidos.append((metodo, url, kwargs.get("json")))
        return httpx.Response(200, json=prediccion, request=httpx.Request(metodo, url))

    monkeypatch.setattr(httpx, "request", responder)
    resultado = ServicioMusiq("http://api").identificar_cancion("le gusta la gasolina")

    assert pedidos == [("POST", "http://api/api/predict", {"texto": "le gusta la gasolina"})]
    assert resultado["probabilidad"] == 0.971
    assert resultado["candidatas"] == [
        {"titulo": "Rompe", "artista": "Daddy Yankee", "probabilidad": 0.01}
    ]


def test_un_fragmento_invalido_vuelve_como_resultado(monkeypatch):
    def responder(metodo, url, **kwargs):
        return httpx.Response(422, json={"detail": "Escribe al menos 3 palabras"},
                              request=httpx.Request(metodo, url))

    monkeypatch.setattr(httpx, "request", responder)
    assert ServicioMusiq("http://api").identificar_cancion("hola") == {
        "error": "Escribe al menos 3 palabras"
    }


@pytest.mark.parametrize("falla", ["conexion", 500])
def test_servicio_caido_lanza_error(monkeypatch, falla):
    def responder(metodo, url, **kwargs):
        if falla == "conexion":
            raise httpx.ConnectError("conexión rechazada")
        return httpx.Response(falla, request=httpx.Request(metodo, url))

    monkeypatch.setattr(httpx, "request", responder)
    with pytest.raises(ServicioNoDisponibleError):
        ServicioMusiq("http://api").ejecutar(Llamada("identificar_cancion", {"fragmento": "x"}))


def test_buscar_en_catalogo_compara_palabras_completas(monkeypatch):
    catalogo = {"total": 5, "canciones": [
        {"titulo": "Rayando el Sol", "artista": "Maná"},
        {"titulo": "Clavado en un Bar", "artista": "Mana"},
        {"titulo": "Gasolina", "artista": "Daddy Yankee"},
        # «mana» aparece dentro de estas palabras, pero no es el artista buscado.
        {"titulo": "La Romana", "artista": "Bad Bunny"},
        {"titulo": "Hablamos Mañana", "artista": "Bad Bunny"},
    ]}

    def responder(metodo, url, **kwargs):
        return httpx.Response(200, json=catalogo, request=httpx.Request(metodo, url))

    monkeypatch.setattr(httpx, "request", responder)
    resultado = ServicioMusiq("http://api").buscar_en_catalogo("MANÁ")
    assert (resultado["total_catalogo"], resultado["encontradas"]) == (5, 2)
    assert {c["artista"] for c in resultado["canciones"]} == {"Maná", "Mana"}


# --- Endpoint POST /api/agente ---


@pytest.fixture
def cliente(limites):
    app.dependency_overrides[router_agente.limites_del_agente] = lambda: limites
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_sin_clave_de_gemini_responde_503(cliente):
    app.state.modelo_agente = None
    respuesta = cliente.post("/api/agente", json={"mensajes": usuario("la de la gasolina")})
    assert respuesta.status_code == 503
    assert "GEMINI_API_KEY" in respuesta.json()["detail"]


def test_endpoint_responde_con_el_registro(cliente):
    app.dependency_overrides[router_agente.modelo_del_agente] = lambda: ModeloSimulado(
        ruta="fuera_de_alcance"
    )
    respuesta = cliente.post("/api/agente", json={"mensajes": usuario("¿qué clima hace?")})
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert (cuerpo["ruta"], cuerpo["accion"]) == ("fuera_de_alcance", "responder")
    assert [p["tipo"] for p in cuerpo["pasos"]] == ["router", "respuesta"]


def test_endpoint_rechaza_una_conversacion_invalida(cliente):
    app.dependency_overrides[router_agente.modelo_del_agente] = lambda: ModeloSimulado()
    respuesta = cliente.post(
        "/api/agente", json={"mensajes": [{"rol": "agente", "texto": "hola"}]}
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["detail"] == "El último mensaje debe ser del usuario"


# --- Endpoint POST /api/agente/en-vivo ---


def eventos(respuesta):
    return [json.loads(linea) for linea in respuesta.text.splitlines() if linea]


def test_en_vivo_envia_cada_paso_y_al_final_la_respuesta(cliente):
    modelo = ModeloSimulado(turnos=[
        llamar("identificar_cancion", fragmento="a ella le gusta la gasolina"),
        Respuesta(texto="Es Gasolina, de Daddy Yankee."),
    ])
    app.dependency_overrides[router_agente.modelo_del_agente] = lambda: modelo
    app.dependency_overrides[router_agente.servicio_del_agente] = lambda: ServicioSimulado()
    respuesta = cliente.post(
        "/api/agente/en-vivo", json={"mensajes": usuario("la de dame más gasolina")}
    )
    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("application/x-ndjson")
    lista = eventos(respuesta)
    pasos = [e["paso"]["tipo"] for e in lista if e["evento"] == "paso"]
    assert pasos == ["router", "decision", "herramienta", "decision", "respuesta"]
    assert lista[-1]["evento"] == "fin"
    final = lista[-1]["respuesta"]
    assert (final["ruta"], final["accion"]) == ("identificar", "responder")
    assert final["resultado"]["titulo"] == "Gasolina"
    # Los pasos en vivo son los mismos que quedan en la respuesta y en el registro.
    assert [e["paso"] for e in lista[:-1]] == final["pasos"]
    assert leer_registro(cliente.app.dependency_overrides[router_agente.limites_del_agente]())[
        -1
    ]["id"] == final["id"]


def test_en_vivo_con_servicio_caido_termina_con_el_mensaje_claro(cliente):
    app.dependency_overrides[router_agente.modelo_del_agente] = lambda: ModeloSimulado(
        turnos=[llamar("identificar_cancion", fragmento="a ella le gusta la gasolina")]
    )
    app.dependency_overrides[router_agente.servicio_del_agente] = lambda: ServicioSimulado(
        falla=True
    )
    lista = eventos(
        cliente.post("/api/agente/en-vivo", json={"mensajes": usuario("dame más gasolina")})
    )
    assert "error" in [e["paso"]["tipo"] for e in lista if e["evento"] == "paso"]
    assert lista[-1]["evento"] == "fin"
    assert lista[-1]["respuesta"]["respuesta"] == agente.SERVICIO_CAIDO


def test_en_vivo_avisa_si_el_agente_falla_sin_respuesta(cliente, monkeypatch):
    def falla(*args, **kwargs):
        raise RuntimeError("algo inesperado")

    monkeypatch.setattr(router_agente, "atender", falla)
    app.dependency_overrides[router_agente.modelo_del_agente] = lambda: ModeloSimulado()
    lista = eventos(cliente.post("/api/agente/en-vivo", json={"mensajes": usuario("hola")}))
    assert lista == [
        {"evento": "error", "detalle": "El agente tuvo un error inesperado. Intenta de nuevo."}
    ]


def test_en_vivo_rechaza_una_conversacion_invalida(cliente):
    app.dependency_overrides[router_agente.modelo_del_agente] = lambda: ModeloSimulado()
    respuesta = cliente.post("/api/agente/en-vivo", json={"mensajes": []})
    assert respuesta.status_code == 422


# --- Confianza del router y uso por ejecución ---


class RouterDudoso(ModeloSimulado):
    def clasificar(self, instrucciones, texto, esquema):
        return {"ruta": "identificar", "motivo": "no dice qué quiere", "confianza": 0.3}


def test_router_poco_seguro_pide_una_aclaracion_sin_herramientas(limites):
    servicio = ServicioSimulado()
    resultado = agente.atender(usuario("hola, tengo una duda"), RouterDudoso(), servicio, limites)
    assert resultado["accion"] == "pedir_informacion"
    assert resultado["respuesta"] == agente.ACLARACION
    assert [p["tipo"] for p in resultado["pasos"]] == ["router", "aclaracion", "respuesta"]
    assert resultado["pasos"][0]["confianza"] == 0.3
    assert servicio.llamadas == []


def test_el_umbral_del_router_se_configura(limites):
    limites["umbral_router"] = 0.2
    modelo = RouterDudoso(turnos=[llamar("pedir_mas_informacion", pregunta="¿Qué dice la letra?")])
    resultado = agente.atender(usuario("hola"), modelo, ServicioSimulado(), limites)
    assert resultado["respuesta"] == "¿Qué dice la letra?"


@pytest.mark.parametrize("valor", [None, "mucha", 7])
def test_una_confianza_rara_no_rompe_el_router(valor):
    assert 0 <= agente._confianza({"confianza": valor}) <= 1


def test_la_respuesta_cuenta_las_llamadas_y_los_tokens(limites):
    class ConUso(ModeloSimulado):
        ultimo_uso = {"tokens_entrada": 100, "tokens_salida": 20}

    modelo = ConUso(turnos=[
        llamar("identificar_cancion", fragmento="a ella le gusta la gasolina"),
        Respuesta(texto="Es Gasolina."),
    ])
    resultado = agente.atender(usuario("la de la gasolina"), modelo, ServicioSimulado(), limites)
    assert resultado["uso"] == {"llamadas_modelo": 3, "tokens_entrada": 300, "tokens_salida": 60}
    assert leer_registro(limites)[-1]["uso"]["llamadas_modelo"] == 3


# --- Evaluación del router como clasificador ---


def test_evaluar_router_calcula_la_exactitud():
    from backend.app.agente.evaluar_router import CASOS, evaluar

    class RouterGuion:
        nombre = "guion"

        def __init__(self, decisiones):
            self.decisiones = list(decisiones)

        def clasificar(self, instrucciones, texto, esquema):
            return self.decisiones.pop(0)

    casos = [
        {"mensaje": "la de la gasolina", "esperado": "identificar"},
        {"mensaje": "hola", "esperado": "aclaracion", "dificil": "no dice qué quiere"},
        {"mensaje": "¿y el clima?", "esperado": "fuera_de_alcance"},
    ]
    resultado = evaluar(RouterGuion([
        {"ruta": "identificar", "motivo": "letra", "confianza": 0.9},
        {"ruta": "catalogo", "motivo": "saludo", "confianza": 0.2},  # bajo el umbral: aclaración
        {"ruta": "catalogo", "motivo": "mal", "confianza": 0.9},
    ]), casos, umbral=0.6, reintentos=0)
    assert [d["destino"] for d in resultado["detalle"]] == ["identificar", "aclaracion", "catalogo"]
    assert (resultado["aciertos"], resultado["exactitud"]) == (2, 0.667)
    assert (resultado["aciertos_dificiles"], resultado["dificiles"]) == (1, 1)
    # Los casos reales del archivo tienen el formato que espera el evaluador.
    reales = json.loads(CASOS.read_text(encoding="utf-8"))
    assert len(reales) >= 15
    assert {c["esperado"] for c in reales} == {*agente.RUTAS, "aclaracion"}
