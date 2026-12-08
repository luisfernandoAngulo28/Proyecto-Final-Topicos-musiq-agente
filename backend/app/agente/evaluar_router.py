"""Evalúa el router como un clasificador: exactitud sobre casos etiquetados.

    python -m backend.app.agente.evaluar_router            # con Gemini (params.yaml)
    python -m backend.app.agente.evaluar_router --local    # con el modelo local de Ollama
    python -m backend.app.agente.evaluar_router --umbral 0.8

Compara el destino efectivo (la ruta elegida, o «aclaracion» si la confianza no alcanza el
umbral) con el esperado en `casos_router.json`. Guarda el resultado con las evidencias del informe.
"""

import argparse
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from backend.app.agente.agente import (
    ESQUEMA_ROUTER,
    INSTRUCCIONES_ROUTER,
    RUTAS,
    UMBRAL_ROUTER,
    _confianza,
    _transcripcion,
)
from backend.app.agente.modelo import ModeloDeLenguaje, ModeloGemini, ModeloNoDisponibleError
from backend.app.agente.modelo_local import ModeloOllama
from src.config import RAIZ, cargar_params

CASOS = Path(__file__).with_name("casos_router.json")


def _clasificar(modelo, mensaje: str, reintentos: int, espera: float) -> dict:
    """Una clasificación; si el modelo no responde (por ejemplo 503), reintenta."""
    for intento in range(reintentos + 1):
        try:
            return modelo.clasificar(
                INSTRUCCIONES_ROUTER,
                _transcripcion([{"rol": "usuario", "texto": mensaje}]),
                ESQUEMA_ROUTER,
            )
        except ModeloNoDisponibleError:
            if intento == reintentos:
                raise
            time.sleep(espera)


def evaluar(
    modelo: ModeloDeLenguaje,
    casos: list[dict],
    umbral: float = UMBRAL_ROUTER,
    reintentos: int = 2,
    espera: float = 10.0,
) -> dict:
    """Clasifica cada caso con el router y devuelve la exactitud y el detalle.

    Si el modelo no responde ni con reintentos, el caso queda como «sin respuesta» y no cuenta
    para la exactitud: es una falla del servicio, no un error de clasificación.
    """
    detalle = []
    for caso in casos:
        inicio = time.perf_counter()
        try:
            decision = _clasificar(modelo, caso["mensaje"], reintentos, espera)
            ruta = decision.get("ruta") if decision.get("ruta") in RUTAS else "fuera_de_alcance"
            confianza = _confianza(decision)
            destino = ruta if confianza >= umbral else "aclaracion"
            motivo = decision.get("motivo", "")
        except ModeloNoDisponibleError as e:
            ruta, confianza, destino, motivo = None, 0.0, "sin_respuesta", str(e)
        detalle.append({
            **caso,
            "ruta": ruta,
            "confianza": confianza,
            "destino": destino,
            "motivo": motivo,
            "acierto": destino == caso["esperado"],
            "segundos": round(time.perf_counter() - inicio, 2),
        })
    respondidos = [d for d in detalle if d["destino"] != "sin_respuesta"]
    aciertos = sum(d["acierto"] for d in respondidos)
    dificiles = [d for d in respondidos if "dificil" in d]
    return {
        "modelo": modelo.nombre,
        "umbral": umbral,
        "casos": len(respondidos),
        "sin_respuesta": len(detalle) - len(respondidos),
        "aciertos": aciertos,
        "exactitud": round(aciertos / len(respondidos), 3) if respondidos else 0.0,
        "aciertos_dificiles": sum(d["acierto"] for d in dificiles),
        "dificiles": len(dificiles),
        "detalle": detalle,
    }


def _modelo(local: bool) -> ModeloDeLenguaje:
    agente = cargar_params()["agente"]
    if local:
        config = agente["modelo_local"]
        return ModeloOllama(config["modelo"], config.get("url", "http://127.0.0.1:11434"),
                            config.get("timeout", 120))
    load_dotenv()
    clave = os.getenv("GEMINI_API_KEY")
    if not clave:
        raise SystemExit("Falta GEMINI_API_KEY en .env (o usa --local)")
    return ModeloGemini(agente["modelo"], clave, agente["timeout_modelo"],
                        agente.get("modelos_respaldo", []))


def main() -> None:
    parser = argparse.ArgumentParser(description="Exactitud del router del agente.")
    parser.add_argument("--local", action="store_true", help="Usar el modelo local de Ollama.")
    parser.add_argument("--umbral", type=float,
                        default=cargar_params()["agente"].get("umbral_router", UMBRAL_ROUTER))
    args = parser.parse_args()

    casos = json.loads(CASOS.read_text(encoding="utf-8"))
    resultado = evaluar(_modelo(args.local), casos, args.umbral)

    print(f"Router · {resultado['modelo']} · umbral {resultado['umbral']}\n")
    for d in resultado["detalle"]:
        marca = "ok " if d["acierto"] else "NO "
        print(f"{marca} {d['esperado']:<17} -> {d['destino']:<17} ({d['confianza']:.2f})  "
              f"{d['mensaje']}")
    print(f"\nExactitud: {resultado['aciertos']}/{resultado['casos']} = "
          f"{resultado['exactitud']:.0%} · difíciles: {resultado['aciertos_dificiles']}/"
          f"{resultado['dificiles']} · sin respuesta del modelo: {resultado['sin_respuesta']}")
    for d in resultado["detalle"]:
        if not d["acierto"] and d["destino"] != "sin_respuesta":
            pista = f" (difícil: {d['dificil']})" if "dificil" in d else ""
            print(f"Fallo: «{d['mensaje']}» esperaba {d['esperado']}, fue a {d['destino']}"
                  f" · motivo: {d['motivo']}{pista}")

    sufijo = "local" if args.local else "gemini"
    salida = RAIZ / "docs" / "evidencias" / f"evaluacion_router_{sufijo}.json"
    salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nGuardado en {salida.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
