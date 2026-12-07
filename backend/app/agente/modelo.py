"""Modelo de lenguaje del agente: la única parte que conoce a Gemini.

El agente solo usa `ModeloDeLenguaje` y `Sesion`. Las pruebas los reemplazan por un modelo
simulado, así que no gastan cuota ni necesitan clave.
"""

import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from google import genai
from google.genai import errors, types


class ModeloNoDisponibleError(Exception):
    """El modelo de lenguaje no respondió: clave inválida, cuota agotada, red o tiempo."""

    def __init__(self, mensaje: str, cuota_agotada: bool = False):
        super().__init__(mensaje)
        self.cuota_agotada = cuota_agotada


@dataclass
class Llamada:
    """Una herramienta que el modelo pidió ejecutar, con sus argumentos."""

    nombre: str
    argumentos: dict[str, Any]


@dataclass
class Respuesta:
    """Turno del modelo: texto final o llamadas a herramientas."""

    texto: str = ""
    llamadas: list[Llamada] = field(default_factory=list)


@dataclass
class Herramienta:
    """Descripción que ve el modelo. `parametros` es un JSON Schema."""

    nombre: str
    descripcion: str
    parametros: dict[str, Any]


class Sesion(Protocol):
    def responder(self) -> Respuesta: ...

    def devolver_resultados(self, resultados: list[tuple[Llamada, dict]]) -> None: ...


class ModeloDeLenguaje(Protocol):
    nombre: str

    def clasificar(self, instrucciones: str, texto: str, esquema: dict) -> dict: ...

    def sesion(
        self, instrucciones: str, herramientas: list[Herramienta], mensajes: list[dict]
    ) -> Sesion: ...


def _contenidos(mensajes: list[dict]) -> list[types.Content]:
    """Conversación del agente ({rol, texto}) en el formato de Gemini."""
    return [
        types.Content(
            role="user" if m["rol"] == "usuario" else "model",
            parts=[types.Part.from_text(text=m["texto"])],
        )
        for m in mensajes
    ]


class SesionGemini:
    """Un especialista conversando con Gemini y sus herramientas."""

    def __init__(self, modelo: "ModeloGemini", config: types.GenerateContentConfig, mensajes):
        self._modelo = modelo
        self._config = config
        self._contenidos = _contenidos(mensajes)

    def responder(self) -> Respuesta:
        respuesta = self._modelo.generar(self._contenidos, self._config)
        candidatas = respuesta.candidates or []
        if candidatas and candidatas[0].content:
            # Se devuelve el turno completo: guarda las firmas de razonamiento que Gemini
            # necesita para seguir después de una llamada a herramienta.
            self._contenidos.append(candidatas[0].content)
        llamadas = [
            Llamada(nombre=c.name, argumentos=dict(c.args or {}))
            for c in respuesta.function_calls or []
        ]
        texto = "" if llamadas else (respuesta.text or "").strip()
        return Respuesta(texto=texto, llamadas=llamadas)

    def devolver_resultados(self, resultados: list[tuple[Llamada, dict]]) -> None:
        partes = [
            types.Part.from_function_response(name=llamada.nombre, response=resultado)
            for llamada, resultado in resultados
        ]
        self._contenidos.append(types.Content(role="user", parts=partes))


class ModeloGemini:
    """Gemini de Google AI Studio, con la clave de GEMINI_API_KEY."""

    # Segundos que se deja de usar un modelo que falló, para no esperarlo en cada pedido.
    PAUSA_CAIDO = 300
    PAUSA_CUOTA = 3600

    def __init__(
        self, nombre: str, api_key: str, timeout_segundos: float, respaldo: list[str] = ()
    ):
        # En el nivel gratuito cada modelo tiene su propia cuota diaria: si uno responde 429
        # o está caído (5xx), se prueba el siguiente. `nombre` dice cuál respondió el último pedido.
        self.modelos = [nombre, *respaldo]
        self.nombre = nombre
        self._pausado_hasta: dict[str, float] = {}
        # Tokens de la última llamada, por hilo: cada pedido a la API corre en su propio hilo.
        self._uso = threading.local()
        self._cliente = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=int(timeout_segundos * 1000),
                # 503 «alta demanda» suele pasar en segundos. 429 (cuota) no se reintenta:
                # en el nivel gratuito no se libera hasta el minuto o el día siguiente.
                retry_options=types.HttpRetryOptions(attempts=3, http_status_codes=[500, 503]),
            ),
        )

    def _candidatos(self) -> list[str]:
        """Los modelos en orden, sin los pausados; si todos lo están, se vuelven a probar."""
        ahora = time.monotonic()
        disponibles = [m for m in self.modelos if self._pausado_hasta.get(m, 0) <= ahora]
        return disponibles or list(self.modelos)

    def _pausar(self, modelo: str, segundos: float) -> None:
        self._pausado_hasta[modelo] = time.monotonic() + segundos

    def generar(self, contenidos, config: types.GenerateContentConfig):
        candidatos = self._candidatos()
        for i, modelo in enumerate(candidatos):
            ultimo = i + 1 == len(candidatos)
            try:
                respuesta = self._cliente.models.generate_content(
                    model=modelo, contents=contenidos, config=config
                )
            except errors.APIError as e:
                # 429: cuota agotada. 5xx: el modelo no responde, por ejemplo 504 cuando
                # Gemini se queda sin tiempo. En ambos casos otro modelo puede responder.
                if e.code == 429 or e.code >= 500:
                    self._pausar(modelo, self.PAUSA_CUOTA if e.code == 429 else self.PAUSA_CAIDO)
                    if not ultimo:
                        continue
                raise ModeloNoDisponibleError(
                    f"Gemini ({modelo}) respondió {e.code}: {e.message}",
                    cuota_agotada=e.code == 429,
                ) from e
            except Exception as e:  # red, tiempo de espera o respuesta inesperada
                self._pausar(modelo, self.PAUSA_CAIDO)
                if not ultimo:
                    continue
                raise ModeloNoDisponibleError(f"No se pudo consultar a Gemini: {e}") from e
            self.nombre = modelo
            meta = getattr(respuesta, "usage_metadata", None)
            self._uso.valor = {
                "tokens_entrada": getattr(meta, "prompt_token_count", None) or 0,
                "tokens_salida": (getattr(meta, "candidates_token_count", None) or 0)
                + (getattr(meta, "thoughts_token_count", None) or 0),
            } if meta else None
            return respuesta

    @property
    def ultimo_uso(self) -> dict | None:
        """Tokens de entrada y salida de la última llamada de este hilo."""
        return getattr(self._uso, "valor", None)

    def clasificar(self, instrucciones: str, texto: str, esquema: dict) -> dict:
        """Una sola respuesta en JSON con el esquema dado (usada por el router)."""
        config = types.GenerateContentConfig(
            system_instruction=instrucciones,
            response_mime_type="application/json",
            response_json_schema=esquema,
        )
        respuesta = self.generar(texto, config)
        try:
            return json.loads(respuesta.text or "")
        except json.JSONDecodeError as e:
            raise ModeloNoDisponibleError("Gemini no devolvió el JSON pedido") from e

    def sesion(
        self, instrucciones: str, herramientas: list[Herramienta], mensajes: list[dict]
    ) -> SesionGemini:
        declaraciones = [
            types.FunctionDeclaration(
                name=h.nombre, description=h.descripcion, parameters_json_schema=h.parametros
            )
            for h in herramientas
        ]
        config = types.GenerateContentConfig(
            system_instruction=instrucciones,
            tools=[types.Tool(function_declarations=declaraciones)],
            # El agente ejecuta las herramientas y cuenta cada llamada: nada automático.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        return SesionGemini(self, config, mensajes)
