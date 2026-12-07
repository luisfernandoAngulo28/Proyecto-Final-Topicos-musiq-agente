"""Carga de models/model.joblib y predicción de un fragmento."""

from pathlib import Path
from typing import Annotated

import joblib
import numpy as np
from fastapi import Depends, HTTPException, Request, status

CANDIDATAS = 5


class Predictor:
    def __init__(self, artefacto: dict, umbral_confianza_baja: float, umbral_parecido: float = 0.0):
        self.pipeline = artefacto["pipeline"]
        self.nombre = artefacto["nombre"]
        self.entrenado_en = artefacto["entrenado_en"]
        self.catalogo = artefacto["catalogo"]
        self.fragmentos = artefacto["fragmentos"]
        self.vectores = artefacto["vectores"]
        self.umbral = umbral_confianza_baja
        self.umbral_parecido = umbral_parecido
        etiquetas = np.asarray(artefacto["etiquetas"])
        self._indices = {e: np.flatnonzero(etiquetas == e) for e in self.catalogo}

    @classmethod
    def cargar(
        cls, ruta: str | Path, umbral_confianza_baja: float, umbral_parecido: float = 0.0
    ) -> "Predictor":
        return cls(joblib.load(ruta), umbral_confianza_baja, umbral_parecido)

    def predecir(self, texto: str) -> dict:
        pasos = self.pipeline.named_steps["prep"].procesar_con_pasos(texto)
        vector = self.pipeline.named_steps["tfidf"].transform([pasos["final"]])
        modelo = self.pipeline.named_steps["modelo"]
        probabilidades = modelo.predict_proba(vector)[0]
        # Coseno contra todos los fragmentos (vectores TF-IDF ya normalizados). Se calcula
        # una sola vez: canción por canción tardaba unos 100 ms con 500 canciones.
        similitudes = (self.vectores @ vector.T).toarray().ravel()
        # KNN da 0 a las canciones que no están entre sus vecinos: a igual probabilidad
        # van primero las de la frase más parecida, no unas al azar.
        parecido = [similitudes[self._indices[clase]].max() for clase in modelo.classes_]
        orden =np.lexsort((-np.asarray(parecido), -probabilidades))[:CANDIDATAS]
        candidatas = [
            {**self.catalogo[modelo.classes_[i]], "probabilidad": float(probabilidades[i])}
            for i in orden
        ]
        mejor = modelo.classes_[orden[0]]
        # Naive Bayes está casi siempre muy seguro, hasta con un texto que no es de ninguna canción:
        # además de la probabilidad, se mira si algún fragmento del catálogo se parece de verdad.
        sin_parecido = float(similitudes.max()) < self.umbral_parecido
        return {
            **candidatas[0],
            "candidatas": candidatas,
            "frase": self._frase_mas_parecida(similitudes, mejor),
            "confianza_baja": candidatas[0]["probabilidad"] < self.umbral or sin_parecido,
            "pasos": pasos,
        }

    def fragmentos_de(self, etiqueta: str) -> list[str]:
        """Fragmentos de entrenamiento de una canción (los usa el modo reto)."""
        return [self.fragmentos[i] for i in self._indices[etiqueta]]

    def _frase_mas_parecida(self, similitudes: np.ndarray, etiqueta: str) -> str | None:
        # Naive Bayes no da la frase: se busca el fragmento de entrenamiento más
        # cercano de la canción elegida.
        indices = self._indices[etiqueta]
        de_la_cancion = similitudes[indices]
        if not de_la_cancion.any():
            return None
        return self.fragmentos[indices[de_la_cancion.argmax()]]


def predictor_cargado(request: Request) -> Predictor:
    predictor = getattr(request.app.state, "predictor", None)
    if predictor is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "El modelo no está cargado")
    return predictor


PredictorCargado = Annotated[Predictor, Depends(predictor_cargado)]
