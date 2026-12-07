"""Agente «Encuentra tu canción».

Patrones (ver docs/informe_agente.md):
1. Router y especialistas: una primera llamada al modelo clasifica la intención y elige
   el flujo: identificar una canción, consultar el catálogo o rechazar el pedido.
2. Tool use: cada especialista pide herramientas con argumentos definidos y usa su
   resultado real; `identificar_cancion` es el clasificador del primer parcial.
3. ReAct, dentro del especialista: decide, actúa, observa el resultado y vuelve a decidir
   si responde, llama otra herramienta o le pide más información al usuario.
"""

from backend.app.agente.herramientas import (
    BUSCAR_CATALOGO,
    IDENTIFICAR,
    PEDIR_INFORMACION,
    ServicioMusiq,
    ServicioNoDisponibleError,
)
from backend.app.agente.modelo import Llamada, ModeloDeLenguaje, ModeloNoDisponibleError
from backend.app.agente.registro import Registro

RUTAS = ("identificar", "catalogo", "fuera_de_alcance")
ROLES = ("usuario", "agente")

INSTRUCCIONES_ROUTER = """\
Eres el router de Musiq, un sistema que identifica canciones en español por su letra.
Lee la conversación y elige la ruta del último pedido del usuario:
- "identificar": quiere saber qué canción es a partir de una letra que recuerda, aunque
  todavía no la haya escrito o esté continuando una búsqueda anterior con más letra.
- "catalogo": pregunta qué canciones o artistas conoce el sistema, o si está una canción.
- "fuera_de_alcance": cualquier otra cosa (clima, tareas, recomendaciones, letras completas,
  canciones en otros idiomas, charla general).
Explica el motivo en una frase corta.
Indica tu confianza entre 0 y 1. Usa menos de 0,5 si el mensaje no dice qué quiere (por ejemplo
«hola», «tengo una duda» o «ayuda»): en ese caso no adivines la ruta. Si pide encontrar o
identificar una canción, aunque todavía no dé la letra, la ruta es "identificar" con confianza alta:
el especialista le pedirá la letra."""

ESQUEMA_ROUTER = {
    "type": "object",
    "properties": {
        "ruta": {"type": "string", "enum": list(RUTAS)},
        "motivo": {"type": "string"},
        "confianza": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["ruta", "motivo", "confianza"],
}

INSTRUCCIONES_IDENTIFICAR = """\
Eres el especialista de Musiq que identifica canciones en español por su letra.
- Si el usuario ya dio letra, llama a identificar_cancion con solo la letra, sin frases como
  «busco la canción que dice». Junta toda la letra que dio en la conversación.
- Si todavía no dio letra, o son menos de 3 palabras de la canción, usa pedir_mas_informacion.
- Si el resultado trae confianza_baja verdadera o un error, no afirmes la canción: usa
  pedir_mas_informacion para pedir otra línea, y menciona la candidata solo como posibilidad.
- Con un resultado confiable, responde en español en 2 o 3 oraciones: canción, artista,
  probabilidad en porcentaje y, si existe, la frase del catálogo que más se parece.
- Nunca nombres una canción que no haya devuelto identificar_cancion ni escribas la letra
  completa."""

INSTRUCCIONES_CATALOGO = """\
Eres el especialista de Musiq que responde preguntas sobre su catálogo de canciones.
- Usa buscar_en_catalogo con el título o el artista que menciona el usuario.
- Si el pedido no dice qué buscar, usa pedir_mas_informacion.
- Responde en español con lo que devolvió la herramienta: si no hay resultados, dilo; no
  inventes canciones. Muestra como máximo 10."""

ESPECIALISTAS = {
    "identificar": (INSTRUCCIONES_IDENTIFICAR, [IDENTIFICAR, PEDIR_INFORMACION]),
    "catalogo": (INSTRUCCIONES_CATALOGO, [BUSCAR_CATALOGO, PEDIR_INFORMACION]),
}

# Como en el ejemplo de router del curso: si el router no está seguro, no adivina, pide aclaración.
UMBRAL_ROUTER = 0.6
ACLARACION = (
    "¿Qué necesitas? Puedo identificar una canción si me escribes un pedazo de su letra, o "
    "decirte qué canciones de un artista conoce Musiq."
)
FUERA_DE_ALCANCE = (
    "Solo puedo ayudarte a encontrar una canción en español a partir de su letra o a "
    "consultar qué canciones conoce Musiq. Escríbeme un pedazo de la letra que recuerdes."
)
SERVICIO_CAIDO = (
    "El servicio que identifica las canciones no está disponible en este momento, así que no "
    "puedo darte un resultado. Intenta de nuevo en unos minutos."
)
MODELO_CAIDO = (
    "El asistente no puede responder ahora porque el modelo de lenguaje no está disponible. "
    "Mientras tanto puedes usar el buscador de la página principal."
)
CUOTA_AGOTADA = (
    "Se agotó por hoy la cuota gratuita del modelo de lenguaje, así que no puedo responder. "
    "Mientras tanto puedes usar el buscador de la página principal."
)
LIMITE_ALCANZADO = (
    "Hice todas las consultas permitidas para este pedido sin un resultado seguro. "
    "¿Puedes escribir otra línea de la canción?"
)


def error_de_los_mensajes(mensajes: list[dict], limites: dict) -> str | None:
    """Mensaje para el usuario si la conversación no se puede atender, o None."""
    if not mensajes:
        return "La conversación está vacía"
    if len(mensajes) > limites["max_mensajes"]:
        return f"La conversación supera los {limites['max_mensajes']} mensajes"
    for mensaje in mensajes:
        if mensaje.get("rol") not in ROLES:
            return "Cada mensaje debe ser del usuario o del agente"
        texto = (mensaje.get("texto") or "").strip()
        if not texto:
            return "Hay un mensaje vacío"
        if len(texto) > limites["max_caracteres"]:
            return f"Un mensaje supera los {limites['max_caracteres']} caracteres"
    if mensajes[-1]["rol"] != "usuario":
        return "El último mensaje debe ser del usuario"
    return None


def _transcripcion(mensajes: list[dict]) -> str:
    return "\n".join(f"{m['rol']}: {m['texto'].strip()}" for m in mensajes)


def _final(registro: Registro, ruta: str | None, accion: str, respuesta: str, **extra) -> dict:
    registro.paso("respuesta", accion=accion)
    uso = {
        "llamadas_modelo": registro.llamadas_modelo,
        "tokens_entrada": sum(p.get("tokens_entrada", 0) for p in registro.datos["pasos"]),
        "tokens_salida": sum(p.get("tokens_salida", 0) for p in registro.datos["pasos"]),
    }
    datos = registro.cerrar(ruta=ruta, accion=accion, respuesta=respuesta, uso=uso, **extra)
    return {
        "id": registro.id,
        "ruta": ruta,
        "accion": accion,
        "respuesta": respuesta,
        "herramientas": [p["nombre"] for p in datos["pasos"] if p["tipo"] == "herramienta"],
        "resultado": extra.get("resultado"),
        "pasos": datos["pasos"],
        "uso": uso,
    }


def _especialista(
    ruta: str, mensajes, modelo: ModeloDeLenguaje, servicio: ServicioMusiq, limites, registro
) -> dict:
    """Ciclo ReAct: el modelo decide; se ejecuta la herramienta y se le devuelve el resultado."""
    instrucciones, herramientas = ESPECIALISTAS[ruta]
    sesion = modelo.sesion(instrucciones, herramientas, mensajes)
    usadas = 0
    ultimo = None
    while True:
        respuesta = sesion.responder()
        registro.llamadas_modelo += 1
        # Los tokens son de la llamada completa: se anotan solo en la primera decisión del turno.
        uso = _uso(modelo)
        if not respuesta.llamadas:
            registro.paso("decision", accion="responder", modelo=modelo.nombre, **uso)
            return _final(registro, ruta, "responder", respuesta.texto or LIMITE_ALCANZADO,
                          resultado=ultimo)
        resultados: list[tuple[Llamada, dict]] = []
        for llamada in respuesta.llamadas:
            if llamada.nombre == PEDIR_INFORMACION.nombre:
                pregunta = str(llamada.argumentos.get("pregunta") or LIMITE_ALCANZADO)
                registro.paso("decision", accion="pedir_informacion", pregunta=pregunta,
                              modelo=modelo.nombre, **uso)
                return _final(registro, ruta, "pedir_informacion", pregunta, resultado=ultimo)
            if usadas >= limites["max_herramientas"]:
                registro.paso("limite", maximo=limites["max_herramientas"])
                return _final(registro, ruta, "limite", LIMITE_ALCANZADO, resultado=ultimo)
            usadas += 1
            registro.paso("decision", accion="herramienta", herramienta=llamada.nombre,
                          modelo=modelo.nombre, **uso)
            uso = {}
            resultado = servicio.ejecutar(llamada)
            registro.paso("herramienta", nombre=llamada.nombre, argumentos=llamada.argumentos,
                          resultado=resultado)
            if llamada.nombre == IDENTIFICAR.nombre and "error" not in resultado:
                ultimo = resultado
            resultados.append((llamada, resultado))
        sesion.devolver_resultados(resultados)


def atender(
    mensajes: list[dict],
    modelo: ModeloDeLenguaje,
    servicio: ServicioMusiq,
    limites: dict,
    al_paso=None,
) -> dict:
    """Atiende el último pedido de la conversación y guarda su registro.

    La conversación debe estar validada con `error_de_los_mensajes`. `al_paso` recibe cada
    paso apenas ocurre, para mostrarlos en vivo.
    """
    registro = Registro(mensajes, al_paso)
    try:
        resultado = _atender(mensajes, modelo, servicio, limites, registro)
    finally:
        registro.guardar(limites["registro"])
    return resultado


def _atender(mensajes, modelo, servicio, limites, registro) -> dict:
    try:
        decision = modelo.clasificar(INSTRUCCIONES_ROUTER, _transcripcion(mensajes),
                                     ESQUEMA_ROUTER)
    except ModeloNoDisponibleError as e:
        return _error_del_modelo(registro, None, e)
    registro.llamadas_modelo += 1

    ruta = decision.get("ruta")
    if ruta not in RUTAS:
        ruta = "fuera_de_alcance"
    confianza = _confianza(decision)
    umbral = limites.get("umbral_router", UMBRAL_ROUTER)
    registro.paso("router", ruta=ruta, motivo=decision.get("motivo", ""), confianza=confianza,
                  modelo=modelo.nombre, **_uso(modelo))
    if confianza < umbral:
        registro.paso("aclaracion", confianza=confianza, umbral=umbral)
        return _final(registro, ruta, "pedir_informacion", ACLARACION)
    if ruta == "fuera_de_alcance":
        return _final(registro, ruta, "responder", FUERA_DE_ALCANCE)

    try:
        return _especialista(ruta, mensajes, modelo, servicio, limites, registro)
    except ServicioNoDisponibleError as e:
        registro.paso("error", origen="servicio", detalle=str(e))
        return _final(registro, ruta, "error", SERVICIO_CAIDO)
    except ModeloNoDisponibleError as e:
        return _error_del_modelo(registro, ruta, e)


def _confianza(decision: dict) -> float:
    """Confianza del router entre 0 y 1; si falta o no es un número, se asume segura."""
    try:
        return round(min(max(float(decision.get("confianza", 1.0)), 0.0), 1.0), 2)
    except (TypeError, ValueError):
        return 1.0


def _uso(modelo) -> dict:
    """Tokens de la última llamada al modelo, si el modelo los informa."""
    return dict(getattr(modelo, "ultimo_uso", None) or {})


def _error_del_modelo(registro, ruta: str | None, error: ModeloNoDisponibleError) -> dict:
    registro.paso("error", origen="modelo", detalle=str(error), cuota_agotada=error.cuota_agotada)
    return _final(registro, ruta, "error", CUOTA_AGOTADA if error.cuota_agotada else MODELO_CAIDO)
