"""Adaptador de Gemini con respuestas construidas con los tipos de google-genai: sin red."""

import pytest
from google.genai import types

from backend.app.agente.herramientas import IDENTIFICAR
from backend.app.agente.modelo import Llamada, ModeloGemini, ModeloNoDisponibleError


def respuesta_con(*partes: types.Part) -> types.GenerateContentResponse:
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(partes)))]
    )


@pytest.fixture
def modelo(monkeypatch):
    modelo = ModeloGemini("modelo-de-prueba", api_key="clave-falsa", timeout_segundos=5)
    modelo.respuestas = []
    modelo.pedidos = []

    def generar(contenidos, config):
        modelo.pedidos.append((list(contenidos) if isinstance(contenidos, list) else contenidos,
                               config))
        return modelo.respuestas.pop(0)

    monkeypatch.setattr(modelo, "generar", generar)
    return modelo


def test_sesion_traduce_llamadas_y_resultados(modelo):
    modelo.respuestas = [
        respuesta_con(types.Part(function_call=types.FunctionCall(
            name="identificar_cancion", args={"fragmento": "dame más gasolina"}
        ))),
        respuesta_con(types.Part.from_text(text="Es Gasolina, de Daddy Yankee.")),
    ]
    sesion = modelo.sesion("instrucciones", [IDENTIFICAR],
                           [{"rol": "usuario", "texto": "la de dame más gasolina"}])

    primera = sesion.responder()
    assert primera.llamadas == [Llamada("identificar_cancion", {"fragmento": "dame más gasolina"})]
    assert primera.texto == ""

    sesion.devolver_resultados([(primera.llamadas[0], {"titulo": "Gasolina"})])
    segunda = sesion.responder()
    assert segunda.texto == "Es Gasolina, de Daddy Yankee."

    # El segundo pedido lleva: usuario, el turno del modelo con la llamada y el resultado.
    contenidos, config = modelo.pedidos[1]
    assert [c.role for c in contenidos] == ["user", "model", "user"]
    resultado = contenidos[2].parts[0].function_response
    assert (resultado.name, resultado.response) == ("identificar_cancion", {"titulo": "Gasolina"})
    assert config.automatic_function_calling.disable is True
    assert config.tools[0].function_declarations[0].name == "identificar_cancion"


def test_conversacion_previa_conserva_los_roles(modelo):
    modelo.respuestas = [respuesta_con(types.Part.from_text(text="ok"))]
    modelo.sesion("x", [IDENTIFICAR], [
        {"rol": "usuario", "texto": "busco una canción"},
        {"rol": "agente", "texto": "¿Qué dice la letra?"},
        {"rol": "usuario", "texto": "dame más gasolina"},
    ]).responder()
    assert [c.role for c in modelo.pedidos[0][0]] == ["user", "model", "user"]


def test_clasificar_lee_el_json(modelo):
    modelo.respuestas = [respuesta_con(types.Part.from_text(
        text='{"ruta": "catalogo", "motivo": "pregunta por un artista"}'
    ))]
    esquema = {"type": "object"}
    assert modelo.clasificar("router", "¿tienen Maná?", esquema) == {
        "ruta": "catalogo", "motivo": "pregunta por un artista"
    }
    config = modelo.pedidos[0][1]
    assert (config.response_mime_type, config.response_json_schema) == ("application/json", esquema)


def test_clasificar_sin_json_es_un_error_del_modelo(modelo):
    modelo.respuestas = [respuesta_con(types.Part.from_text(text="no sé"))]
    with pytest.raises(ModeloNoDisponibleError):
        modelo.clasificar("router", "hola", {"type": "object"})


def test_un_fallo_de_red_es_un_error_del_modelo(monkeypatch):
    modelo = ModeloGemini("modelo-de-prueba", api_key="clave-falsa", timeout_segundos=5)

    def falla(**kwargs):
        raise TimeoutError("sin respuesta")

    monkeypatch.setattr(modelo._cliente.models, "generate_content", falla)
    with pytest.raises(ModeloNoDisponibleError, match="sin respuesta"):
        modelo.clasificar("router", "hola", {"type": "object"})
