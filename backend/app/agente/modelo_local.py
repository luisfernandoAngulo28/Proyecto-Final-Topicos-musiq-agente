"""Modelo de lenguaje local con Ollama, y el respaldo de Gemini hacia el modelo local.

`ModeloOllama` implementa la misma interfaz que `ModeloGemini` (`ModeloDeLenguaje` y `Sesion`),
así el agente lo usa sin cambios. `ModeloConRespaldo` usa primero Gemini y, si todos sus modelos
fallan, sigue con el modelo local, incluso en medio de una conversación con herramientas.
"""

import json
import threading

import httpx

from backend.app.agente.modelo import (
    Herramienta,
    Llamada,
    ModeloDeLenguaje,
    ModeloNoDisponibleError,
    Respuesta,
    Sesion,
)


def _mensajes_ollama(instrucciones: str, mensajes: list[dict]) -> list[dict]:
    """Conversación del agente ({rol, texto}) en el formato de Ollama."""
    return [{"role": "system", "content": instrucciones}] + [
        {"role": "user" if m["rol"] == "usuario" else "assistant", "content": m["texto"]}
        for m in mensajes
    ]


def _argumento(herramienta: Herramienta) -> str:
    """Nombre del único argumento de la herramienta (fragmento, consulta o pregunta)."""
    propiedades = herramienta.parametros.get("properties", {})
    return (herramienta.parametros.get("required") or list(propiedades))[0]


GUIA_JSON = """

Responde SIEMPRE con un objeto JSON y nada más:
- Para usar una herramienta: {{"accion": "usar_herramienta", "herramienta": "<nombre>",
  "argumento": "<valor>"}}
- Para dar la respuesta final al usuario:
  {{"accion": "responder", "texto": "<respuesta en español>"}}

Herramientas disponibles:
{lista}

Si el mensaje del usuario no trae ninguna frase de la letra (por ejemplo «ayúdame a encontrar
una canción»), no uses identificar_cancion: pide un fragmento con pedir_mas_informacion.
Si necesitas una herramienta, úsala antes de responder. Cuando recibas su resultado, responde
con accion "responder" usando solo ese resultado, sin inventar canciones."""


class SesionOllama:
    """Un especialista conversando con el modelo local.

    Los modelos pequeños (1.5B) casi nunca usan las llamadas nativas a herramientas, pero sí siguen
    una salida JSON con esquema: el modelo elige la acción y la herramienta de una lista cerrada.
    """

    def __init__(self, modelo: "ModeloOllama", herramientas: list[Herramienta], mensajes):
        self._modelo = modelo
        self._argumentos = {h.nombre: _argumento(h) for h in herramientas}
        self._esquema = {
            "type": "object",
            "properties": {
                "accion": {"type": "string", "enum": ["usar_herramienta", "responder"]},
                "herramienta": {"type": "string", "enum": [h.nombre for h in herramientas]},
                "argumento": {"type": "string"},
                "texto": {"type": "string"},
            },
            "required": ["accion"],
        }
        self._mensajes = mensajes

    def responder(self) -> Respuesta:
        mensaje = self._modelo.chat(self._mensajes, formato=self._esquema)
        contenido = (mensaje.get("content") or "").strip()
        try:
            datos = json.loads(contenido)
        except json.JSONDecodeError as e:
            raise ModeloNoDisponibleError("El modelo local no devolvió el JSON pedido") from e
        self._mensajes.append({"role": "assistant", "content": contenido})
        nombre = datos.get("herramienta")
        if datos.get("accion") == "usar_herramienta" and nombre in self._argumentos:
            argumentos = {self._argumentos[nombre]: str(datos.get("argumento") or "")}
            return Respuesta(llamadas=[Llamada(nombre, argumentos)])
        return Respuesta(texto=str(datos.get("texto") or "").strip())

    def devolver_resultados(self, resultados: list[tuple[Llamada, dict]]) -> None:
        for llamada, resultado in resultados:
            self._mensajes.append(
                {
                    "role": "user",
                    "content": f"Resultado de la herramienta {llamada.nombre}: "
                    + json.dumps(resultado, ensure_ascii=False),
                }
            )

    def repetir_turno(
        self, llamadas: list[Llamada], resultados: list[tuple[Llamada, dict]]
    ) -> None:
        """Agrega un turno que ya ocurrió con otro modelo: sus llamadas y sus resultados."""
        for ll in llamadas:
            argumento = next(iter(ll.argumentos.values()), "")
            self._mensajes.append(
                {
                    "role": "assistant",
                    "content": json.dumps(
                        {
                            "accion": "usar_herramienta",
                            "herramienta": ll.nombre,
                            "argumento": argumento,
                        },
                        ensure_ascii=False,
                    ),
                }
            )
        self.devolver_resultados(resultados)


class ModeloOllama:
    """Modelo local servido por Ollama (por ejemplo qwen2.5:1.5b-instruct)."""

    def __init__(
        self, nombre: str, url: str = "http://127.0.0.1:11434", timeout_segundos: float = 90
    ):
        self.modelo = nombre
        self.nombre = f"{nombre} (local)"
        self.url = url.rstrip("/")
        self.timeout = timeout_segundos
        self._uso = threading.local()

    @property
    def ultimo_uso(self) -> dict | None:
        """Tokens de entrada y salida de la última llamada de este hilo."""
        return getattr(self._uso, "valor", None)

    def chat(self, mensajes: list[dict], herramientas=None, formato=None) -> dict:
        cuerpo = {
            "model": self.modelo,
            "messages": mensajes,
            "stream": False,
            "options": {"temperature": 0},
        }
        if herramientas:
            cuerpo["tools"] = herramientas
        if formato:
            cuerpo["format"] = formato
        try:
            respuesta = httpx.post(self.url + "/api/chat", json=cuerpo, timeout=self.timeout)
        except httpx.HTTPError as e:
            raise ModeloNoDisponibleError(f"No se pudo consultar al modelo local: {e}") from e
        if respuesta.status_code != 200:
            raise ModeloNoDisponibleError(
                f"El modelo local respondió {respuesta.status_code}: {respuesta.text[:200]}"
            )
        datos = respuesta.json()
        self._uso.valor = {
            "tokens_entrada": datos.get("prompt_eval_count") or 0,
            "tokens_salida": datos.get("eval_count") or 0,
        }
        return datos.get("message") or {}

    def clasificar(self, instrucciones: str, texto: str, esquema: dict) -> dict:
        """Una sola respuesta en JSON con el esquema dado (usada por el router)."""
        mensaje = self.chat(
            [{"role": "system", "content": instrucciones}, {"role": "user", "content": texto}],
            formato=esquema,
        )
        try:
            return json.loads(mensaje.get("content") or "")
        except json.JSONDecodeError as e:
            raise ModeloNoDisponibleError("El modelo local no devolvió el JSON pedido") from e

    def sesion(
        self, instrucciones: str, herramientas: list[Herramienta], mensajes: list[dict]
    ) -> SesionOllama:
        lista = "\n".join(
            f"- {h.nombre} (argumento: {_argumento(h)}): {h.descripcion}" for h in herramientas
        )
        sistema = instrucciones + GUIA_JSON.format(lista=lista)
        return SesionOllama(self, herramientas, _mensajes_ollama(sistema, mensajes))


class SesionConRespaldo:
    """Usa la sesión del modelo principal; si falla, sigue con la del respaldo.

    Para no perder lo hecho, el respaldo recibe los turnos con herramientas que ya ocurrieron.
    """

    def __init__(self, compuesto: "ModeloConRespaldo", instrucciones, herramientas, mensajes):
        self._compuesto = compuesto
        self._datos = (instrucciones, herramientas, mensajes)
        self._actual: Sesion = compuesto.principal.sesion(instrucciones, herramientas, mensajes)
        self._en_respaldo = False
        self._turnos: list[tuple[list[Llamada], list[tuple[Llamada, dict]]]] = []
        self._ultimas: list[Llamada] = []

    def responder(self) -> Respuesta:
        try:
            respuesta = self._actual.responder()
        except ModeloNoDisponibleError:
            if self._en_respaldo:
                raise
            self._pasar_al_respaldo()
            respuesta = self._actual.responder()
        self._compuesto.nombre = (
            self._compuesto.respaldo.nombre
            if self._en_respaldo
            else self._compuesto.principal.nombre
        )
        self._ultimas = respuesta.llamadas
        return respuesta

    def devolver_resultados(self, resultados: list[tuple[Llamada, dict]]) -> None:
        self._turnos.append((self._ultimas, resultados))
        self._actual.devolver_resultados(resultados)

    def _pasar_al_respaldo(self) -> None:
        sesion = self._compuesto.respaldo.sesion(*self._datos)
        for llamadas, resultados in self._turnos:
            sesion.repetir_turno(llamadas, resultados)
        self._actual = sesion
        self._en_respaldo = True


class ModeloConRespaldo:
    """Gemini primero; si no responde (cuota, caída o sin internet), el modelo local."""

    def __init__(self, principal: ModeloDeLenguaje, respaldo: ModeloOllama):
        self.principal = principal
        self.respaldo = respaldo
        self.nombre = principal.nombre

    @property
    def ultimo_uso(self) -> dict | None:
        """Tokens de la última llamada, del modelo que respondió."""
        modelo = self.respaldo if self.nombre == self.respaldo.nombre else self.principal
        return getattr(modelo, "ultimo_uso", None)

    def clasificar(self, instrucciones: str, texto: str, esquema: dict) -> dict:
        try:
            resultado = self.principal.clasificar(instrucciones, texto, esquema)
            self.nombre = self.principal.nombre
        except ModeloNoDisponibleError:
            resultado = self.respaldo.clasificar(instrucciones, texto, esquema)
            self.nombre = self.respaldo.nombre
        return resultado

    def sesion(self, instrucciones, herramientas, mensajes) -> SesionConRespaldo:
        return SesionConRespaldo(self, instrucciones, herramientas, mensajes)
