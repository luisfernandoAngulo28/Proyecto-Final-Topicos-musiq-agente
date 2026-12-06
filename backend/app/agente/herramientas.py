"""Herramientas del agente: el servicio del primer parcial, llamado por HTTP.

`identificar_cancion` usa POST /api/predict (el clasificador entrenado) y
`buscar_en_catalogo` usa GET /api/catalogo. Se llaman por HTTP y no importando el
predictor, así el agente usa el servicio tal como está desplegado y nota si se cae.
"""

import os
import re
import unicodedata

import httpx

from backend.app.agente.modelo import Herramienta, Llamada

URL_SERVICIO = os.getenv("AGENTE_API_URL", "http://127.0.0.1:8000")


class ServicioNoDisponibleError(Exception):
    """La API de predicción no respondió o falló (5xx, red o tiempo de espera)."""


IDENTIFICAR = Herramienta(
    nombre="identificar_cancion",
    descripcion=(
        "Identifica la canción a partir de un fragmento de su letra con el clasificador del "
        "primer parcial. Devuelve la canción más probable, otras candidatas, la frase del "
        "catálogo más parecida y si la confianza es baja."
    ),
    parametros={
        "type": "object",
        "properties": {
            "fragmento": {
                "type": "string",
                "description": "Solo la letra que recuerda el usuario, sin el resto del pedido.",
            }
        },
        "required": ["fragmento"],
    },
)

BUSCAR_CATALOGO = Herramienta(
    nombre="buscar_en_catalogo",
    descripcion=(
        "Busca canciones del catálogo por título o artista. Sirve para saber si una canción "
        "o un artista están entre las que el sistema puede reconocer."
    ),
    parametros={
        "type": "object",
        "properties": {
            "consulta": {"type": "string", "description": "Título o artista a buscar."}
        },
        "required": ["consulta"],
    },
)

PEDIR_INFORMACION = Herramienta(
    nombre="pedir_mas_informacion",
    descripcion=(
        "Pregunta algo al usuario y termina el turno. Úsala cuando falta letra para "
        "identificar la canción o cuando el resultado del clasificador no es confiable."
    ),
    parametros={
        "type": "object",
        "properties": {
            "pregunta": {"type": "string", "description": "Lo que se le pregunta al usuario."}
        },
        "required": ["pregunta"],
    },
)


def palabras(texto: str) -> set[str]:
    """Palabras sin tildes, mayúsculas ni signos: «Maná» y «mana» deben coincidir."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return set(re.findall(r"[a-z0-9]+", sin_tildes.lower()))


class ServicioMusiq:
    """Cliente de la API del primer parcial."""

    def __init__(self, url: str = URL_SERVICIO, timeout: float = 10.0, candidatas: int = 3):
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.candidatas = candidatas

    def _pedir(self, metodo: str, ruta: str, **kwargs) -> httpx.Response:
        try:
            respuesta = httpx.request(metodo, self.url + ruta, timeout=self.timeout, **kwargs)
        except httpx.HTTPError as e:
            raise ServicioNoDisponibleError(f"No se pudo conectar con {ruta}: {e}") from e
        if respuesta.status_code >= 500:
            raise ServicioNoDisponibleError(f"{ruta} respondió {respuesta.status_code}")
        return respuesta

    def identificar_cancion(self, fragmento: str) -> dict:
        respuesta = self._pedir("POST", "/api/predict", json={"texto": fragmento})
        if respuesta.status_code == 422:
            # Error del pedido (texto vacío, menos de 3 palabras...): el modelo puede
            # corregirlo pidiendo más letra, así que vuelve como resultado y no como fallo.
            return {"error": respuesta.json().get("detail", "Fragmento no válido")}
        respuesta.raise_for_status()
        datos = respuesta.json()
        return {
            "titulo": datos["titulo"],
            "artista": datos["artista"],
            "probabilidad": round(datos["probabilidad"], 3),
            "confianza_baja": datos["confianza_baja"],
            "frase_parecida": datos.get("frase"),
            "candidatas": [
                {
                    "titulo": c["titulo"],
                    "artista": c["artista"],
                    "probabilidad": round(c["probabilidad"], 3),
                }
                for c in datos["candidatas"][1 : self.candidatas + 1]
            ],
        }

    def buscar_en_catalogo(self, consulta: str) -> dict:
        respuesta = self._pedir("GET", "/api/catalogo")
        respuesta.raise_for_status()
        canciones = respuesta.json()["canciones"]
        # Palabras completas: buscar «Maná» no debe traer «La Romana» ni «Mañana».
        buscadas = palabras(consulta)
        encontradas = [
            c for c in canciones if buscadas <= palabras(f"{c['titulo']} {c['artista']}")
        ]
        return {"total_catalogo": len(canciones), "encontradas": len(encontradas),
                "canciones": encontradas[:10]}

    def ejecutar(self, llamada: Llamada) -> dict:
        """Ejecuta una herramienta del servicio. Lanza ServicioNoDisponibleError si la API falla."""
        if llamada.nombre == IDENTIFICAR.nombre:
            return self.identificar_cancion(str(llamada.argumentos.get("fragmento", "")))
        if llamada.nombre == BUSCAR_CATALOGO.nombre:
            return self.buscar_en_catalogo(str(llamada.argumentos.get("consulta", "")))
        return {"error": f"Herramienta desconocida: {llamada.nombre}"}
