"""Modelo local con Ollama y respaldo desde Gemini, sin red: se simulan las respuestas HTTP."""

import copy

import httpx
import pytest

from backend.app.agente import agente
from backend.app.agente.herramientas import IDENTIFICAR
from backend.app.agente.modelo import Llamada, ModeloNoDisponibleError, Respuesta
from backend.app.agente.modelo_local import ModeloConRespaldo, ModeloOllama
from backend.app.routers import agente as router_agente


def ollama_que_responde(monkeypatch, mensajes):
    """Simula /api/chat: devuelve los mensajes dados en orden y guarda los pedidos."""
    pedidos = []

    def post(url, json=None, timeout=None):
        pedidos.append(copy.deepcopy(json))  # la sesión sigue modificando su lista
        return httpx.Response(200, json={"message": mensajes.pop(0)},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    return pedidos


def test_clasificar_pide_json_con_el_esquema(monkeypatch):
    pedidos = ollama_que_responde(monkeypatch, [
        {"role": "assistant", "content": '{"ruta": "catalogo", "motivo": "pregunta por Maná"}'}
    ])
    esquema = {"type": "object"}
    resultado = ModeloOllama("qwen2.5:1.5b-instruct").clasificar("router", "¿Tienen Maná?", esquema)
    assert resultado == {"ruta": "catalogo", "motivo": "pregunta por Maná"}
    assert pedidos[0]["format"] == esquema
    assert pedidos[0]["model"] == "qwen2.5:1.5b-instruct"
    assert pedidos[0]["options"]["temperature"] == 0
    assert [m["role"] for m in pedidos[0]["messages"]] == ["system", "user"]


def test_sesion_elige_la_herramienta_con_json(monkeypatch):
    pedidos = ollama_que_responde(monkeypatch, [
        {"role": "assistant", "content": '{"accion": "usar_herramienta", '
         '"herramienta": "identificar_cancion", "argumento": "dame más gasolina"}'},
        {"role": "assistant", "content": '{"accion": "responder", '
         '"texto": "Es Gasolina, de Daddy Yankee."}'},
    ])
    sesion = ModeloOllama("local").sesion(
        "instrucciones", [IDENTIFICAR], [{"rol": "usuario", "texto": "la de dame más gasolina"}]
    )
    primera = sesion.responder()
    assert primera.llamadas == [Llamada("identificar_cancion", {"fragmento": "dame más gasolina"})]
    sesion.devolver_resultados([(primera.llamadas[0], {"titulo": "Gasolina"})])
    assert sesion.responder().texto == "Es Gasolina, de Daddy Yankee."

    esquema = pedidos[0]["format"]
    assert esquema["properties"]["herramienta"]["enum"] == ["identificar_cancion"]
    assert "identificar_cancion (argumento: fragmento)" in pedidos[0]["messages"][0]["content"]
    segundo = pedidos[1]["messages"]
    assert [m["role"] for m in segundo] == ["system", "user", "assistant", "user"]
    assert segundo[-1]["content"].startswith("Resultado de la herramienta identificar_cancion")


def test_una_herramienta_que_no_existe_se_trata_como_respuesta(monkeypatch):
    ollama_que_responde(monkeypatch, [
        {"role": "assistant", "content": '{"accion": "usar_herramienta", '
         '"herramienta": "borrar_todo", "texto": "No puedo hacer eso."}'},
    ])
    sesion = ModeloOllama("local").sesion("x", [IDENTIFICAR], [{"rol": "usuario", "texto": "hola"}])
    respuesta = sesion.responder()
    assert respuesta.llamadas == []
    assert respuesta.texto == "No puedo hacer eso."


@pytest.mark.parametrize("falla", [
    httpx.ConnectError("sin Ollama"),
    httpx.Response(404, text="model not found", request=httpx.Request("POST", "http://x")),
])
def test_si_ollama_no_responde_es_un_error_del_modelo(monkeypatch, falla):
    def post(url, json=None, timeout=None):
        if isinstance(falla, Exception):
            raise falla
        return falla

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(ModeloNoDisponibleError):
        ModeloOllama("local").clasificar("router", "hola", {"type": "object"})


class GeminiQueFalla:
    """Responde algunos turnos y después falla, como Gemini sin cuota."""

    nombre = "gemini-simulado"

    def __init__(self, turnos_antes_de_fallar=(), clasifica=True):
        self.turnos = list(turnos_antes_de_fallar)
        self.clasifica = clasifica

    def clasificar(self, instrucciones, texto, esquema):
        if not self.clasifica:
            raise ModeloNoDisponibleError("cuota agotada", cuota_agotada=True)
        return {"ruta": "identificar", "motivo": "gemini"}

    def sesion(self, instrucciones, herramientas, mensajes):
        return self

    def responder(self):
        if not self.turnos:
            raise ModeloNoDisponibleError("cuota agotada", cuota_agotada=True)
        return self.turnos.pop(0)

    def devolver_resultados(self, resultados):
        pass


def test_si_gemini_falla_el_router_usa_el_modelo_local(monkeypatch):
    ollama_que_responde(monkeypatch, [
        {"role": "assistant", "content": '{"ruta": "catalogo", "motivo": "local"}'}
    ])
    modelo = ModeloConRespaldo(GeminiQueFalla(clasifica=False), ModeloOllama("qwen"))
    assert modelo.clasificar("router", "¿Tienen Maná?", {})["motivo"] == "local"
    assert modelo.nombre == "qwen (local)"


def test_el_modelo_local_sigue_la_conversacion_con_lo_ya_hecho(monkeypatch):
    """Gemini pidió la herramienta y después se quedó sin cuota: el local recibe ese turno."""
    pedidos = ollama_que_responde(monkeypatch, [
        {"role": "assistant", "content": '{"accion": "responder", '
         '"texto": "Es Gasolina, de Daddy Yankee."}'},
    ])
    gemini = GeminiQueFalla([Respuesta(llamadas=[Llamada("identificar_cancion",
                                                          {"fragmento": "dame más gasolina"})])])
    modelo = ModeloConRespaldo(gemini, ModeloOllama("qwen"))
    sesion = modelo.sesion("instrucciones", [IDENTIFICAR],
                           [{"rol": "usuario", "texto": "dame más gasolina"}])

    primera = sesion.responder()
    assert modelo.nombre == "gemini-simulado"
    sesion.devolver_resultados([(primera.llamadas[0], {"titulo": "Gasolina"})])
    assert sesion.responder().texto == "Es Gasolina, de Daddy Yankee."
    assert modelo.nombre == "qwen (local)"

    mensajes = pedidos[0]["messages"]
    assert [m["role"] for m in mensajes] == ["system", "user", "assistant", "user"]
    assert '"herramienta": "identificar_cancion"' in mensajes[2]["content"]
    assert mensajes[3]["content"].startswith("Resultado de la herramienta identificar_cancion")


def test_el_agente_completo_funciona_con_el_modelo_local(monkeypatch, tmp_path):
    ollama_que_responde(monkeypatch, [
        {"role": "assistant", "content": '{"ruta": "fuera_de_alcance", "motivo": "el clima"}'}
    ])
    limites = {"max_herramientas": 3, "max_mensajes": 10, "max_caracteres": 1000,
               "registro": str(tmp_path / "agente.jsonl")}
    resultado = agente.atender([{"rol": "usuario", "texto": "¿qué clima hace?"}],
                               ModeloOllama("qwen"), servicio=None, limites=limites)
    assert resultado["ruta"] == "fuera_de_alcance"
    assert resultado["respuesta"] == agente.FUERA_DE_ALCANCE
    assert resultado["pasos"][0]["modelo"] == "qwen (local)"


@pytest.mark.parametrize(("clave", "activo", "esperado"), [
    ("clave", False, "ModeloGemini"),
    ("clave", True, "ModeloConRespaldo"),
    (None, True, "ModeloOllama"),
    (None, False, None),
])
def test_crear_modelo_segun_la_configuracion(monkeypatch, clave, activo, esperado):
    limites = {"modelo": "gemini-x", "modelos_respaldo": [], "timeout_modelo": 5,
               "modelo_local": {"activo": activo, "modelo": "qwen", "url": "http://local"}}
    monkeypatch.setattr(router_agente, "limites_del_agente", lambda: limites)
    if clave:
        monkeypatch.setenv("GEMINI_API_KEY", clave)
    else:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    modelo = router_agente.crear_modelo()
    assert (type(modelo).__name__ if modelo else None) == esperado


def test_ollama_informa_los_tokens(monkeypatch):
    def post(url, json=None, timeout=None):
        return httpx.Response(200, json={
            "message": {"role": "assistant", "content": '{"ruta": "catalogo", "motivo": "x"}'},
            "prompt_eval_count": 90, "eval_count": 12,
        }, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    modelo = ModeloOllama("qwen")
    modelo.clasificar("router", "hola", {"type": "object"})
    assert modelo.ultimo_uso == {"tokens_entrada": 90, "tokens_salida": 12}
