# Contribuciones

Cada integrante completa su sección con lo que hizo. Lo escrito aquí debe coincidir
con sus commits y pull requests en el historial de Git.

| Rol | Integrante | Usuario de GitHub |
|---|---|---|
| Frontend 1 | Daniel | Joabits |
| Frontend 2 | Julio | juliocqd667-sudo |
| Backend 1 | Fernando Angulo | luisfernandoAngulo28 |
| Backend 2 | Victor Lozada | vicloz2003 |

## Frontend 1

Ramas `frontend1-daniel` (aplicación), `frontend1-daniel-modelo` (modelo),
`frontend1-daniel-informe` (informe), `frontend1-daniel-correcciones` (correcciones) y
`frontend1-daniel-canciones-demo` (catálogo de 500 canciones) · detalle técnico en
[informe de Frontend 1](docs/informe_frontend1.md).

- **Aplicación:** base de React + Vite (rutas, cliente de la API, sesión y tema claro y
  oscuro); búsqueda por texto y por voz con la Web Speech API; resultado con candidatas y
  frase que coincide; botón «¿Era esta?»; carga de fragmentos por archivo y descarga de
  los resultados; nombre y logo de la app; diseño para todos los tamaños de pantalla; catálogo
  completo con buscador en Métricas (`frontend/src/components/Catalogo.jsx`).
- **Datos:** catálogo de 500 canciones con la lista `canciones_demo` de `params.yaml` (letras de
  LRCLIB) y las más vistas del espejo de Genius, leído por partes con `pyarrow`; recuperación de
  las tildes de los artistas y descarte de remixes y versiones con versos repetidos
  (`src/data/descarga.py`, `src/data/fragmentos.py`).
- **NLP:** vectorizador TF-IDF con n-gramas de palabras (1 y 1–2) y de caracteres (3–5) y
  sus parámetros documentados (`src/nlp/vectorizador.py`); ruido simulado para la prueba con
  errores: quitar palabras, borrar tildes y cambiar letras (`src/data/ruido.py`).
- **Machine learning:** Naive Bayes multinomial con grilla de `alpha` (`src/models/nb.py`);
  análisis de errores del modelo final (`notebooks/02_errores.ipynb`,
  `src/models/errores.py`); ajuste de `alpha` y `max_features` para 500 canciones, modelo
  final con toda la letra y aviso de confianza baja por parecido
  (`backend/app/prediccion.py`).
- **Presentación:** diapositivas finales con las cifras del catálogo real y notas para el
  expositor (`presentacion_musiq.pptx`).
- **Pull requests:** [#7](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/7),
  [#9](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/9),
  [#11](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/11),
  [#14](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/14) y
  [#18](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/18); pases de
  `staging` a `main`: [#10](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/10),
  [#12](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/12) y
  [#15](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/15).
- **Uso de IA:** asistido por Claude (Anthropic) en el código, las pruebas y la documentación;
  los commits de #7 y #9 llevan `Co-Authored-By: Claude`. Los de #11, #14 y #18 se hicieron con
  la misma ayuda, aunque no lleven esa línea.

## Frontend 2

Rama `frontend2-julio` · detalle técnico en [informe de Frontend 2](docs/informe_frontend2.md).

- **Aplicación:** pantallas de ingreso y registro (`/ingreso`), historial con filtros,
  paginación y cambio de respuesta «¿Era esta?» (`/historial`), vista interactiva del
  preprocesamiento paso a paso (`/analizar`) y panel de métricas y explorador del
  catálogo (`/metricas`).
- **NLP y datos:** limpieza de marcas editoriales y repeticiones de Genius
  (`src/nlp/limpieza.py`); descarga del dataset desde Kaggle (`src/data/descarga.py`),
  filtrado a español, construcción del catálogo de 500 canciones y fragmentos de 2 líneas
  sin duplicados y división 80/20 por canción (`src/data/fragmentos.py`,
  `src/data/catalogo.py`).
- **Machine learning:** métricas de evaluación (`top-1`, `top-5`, `artista`) y las tres
  pruebas del sistema: prueba limpia, prueba con errores y prueba con usuarios reales
  (`src/models/evaluacion.py`, `notebooks/01_exploracion.ipynb`).
- **Pull requests:** integrado en `staging` y `main` desde `frontend2-julio`.
- **Uso de IA:** asistido por IA (Gemini / Antigravity y Claude) en el código, las pruebas,
  el notebook exploratorio y la documentación.

## Backend 1

Rama `backend1-fernando-angulo` · detalle técnico en
[informe de Backend 1](docs/informe_backend1.md).

- **Aplicación:** PostgreSQL 16 con Docker Compose; tablas de usuarios y búsquedas
  (SQLAlchemy); registro y login con bcrypt y JWT de 8 horas (`/api/auth/registro`,
  `/api/auth/login`, `/api/auth/yo`); historial con filtros y paginación y respuesta
  «¿Era esta?» (`/api/historial`, `PUT /api/historial/{id}/respuesta`); métrica de
  acierto con usuarios reales.
- **NLP:** normalización (`src/nlp/normalizacion.py`: minúsculas, URLs, números,
  puntuación, emojis, letras alargadas; tildes y ñ justificadas) y tokenización
  (`src/nlp/tokenizacion.py`) con casos difíciles del dominio.
- **Machine learning:** KNN con TF-IDF y distancia coseno, ajuste con validación
  cruzada, top-5 y frase más parecida; líneas base (siempre la misma canción y
  búsqueda literal); comparación y análisis de errores.
- **Pull requests:** [#2](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/2),
  [#4](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/4)
- **Uso de IA:** asistido por Claude (Anthropic); los commits llevan
  `Co-Authored-By: Claude`.

## Backend 2

Rama `backend-2` · endpoints documentados en [documentación de la API](docs/api.md).

- **Aplicación:** API con FastAPI (CORS, Swagger en `/api/docs`, `/api/health`); carga de
  `models/model.joblib` al iniciar; `POST /api/predict` con las 5 candidatas, la frase más
  parecida, el aviso de confianza baja y los pasos del preprocesamiento;
  `POST /api/predict/batch` con errores por fila; `GET /api/catalogo` y `GET /api/metrics`;
  validaciones de texto y archivo (422 con mensaje claro); pruebas con pytest (100 % de
  cobertura en `prediccion.py`, `validaciones.py` y los routers de predicción, catálogo y
  métricas; 96 % en `main.py`).
- **NLP:** `TextPreprocessor` y `params.yaml`; stop words en dos modos (solo muletillas, o
  la lista de spaCy más las muletillas); stemming con Snowball y lematización con spaCy.
- **Machine learning:** GridSearchCV sobre las variantes de NLP (raíces × stop words ×
  n-gramas) y los 2 modelos (KNN y Naive Bayes); entrenamiento con un comando (`python -m src.pipeline`) y modo rápido
  (`--rapido`); métricas de la prueba limpia en `metrics.json`.
- **Pull requests:** [#1](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/1),
  [#3](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/3),
  [#5](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/5),
  [#8](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/8);
  revisé [#2](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/2),
  [#4](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/4) y
  [#6](https://github.com/Clasificador-Musica-y-letra/identificador-canciones/pull/6).
- **Uso de IA:** asistido por Claude (Anthropic); los commits hasta el 31 de octubre llevan
  `Co-Authored-By: Claude`.
