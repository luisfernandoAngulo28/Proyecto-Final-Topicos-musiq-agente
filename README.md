# Musiq

Identificador de canciones por letra: escribe o canta un fragmento de una canción en
español y el sistema dice cómo se llama y quién la canta.

Proyecto integrador de **Tópicos y Programación Avanzada**. La tarea es una
clasificación de texto supervisada multiclase: cada canción del catálogo es una clase.
El fragmento pasa por un pipeline de NLP (limpieza, normalización, stop words,
stemming o lematización, n-gramas y TF-IDF) y lo clasifica un modelo KNN o Naive Bayes.

## Arquitectura

```
Entrenamiento:  dataset de Genius y LRCLIB → python -m src.pipeline → models/model.joblib
Uso:            navegador → frontend (React + Vite) → API (FastAPI) → model.joblib
                                                               └→ PostgreSQL (historial)
```

El backend carga el pipeline guardado y nunca reimplementa el preprocesamiento:
el entrenamiento y la API ejecutan exactamente el mismo código.

## Proyecto final: agente de IA

Este repositorio es individual (Luis Fernando Angulo). Parte del primer parcial, marcado con el
tag `primer-parcial`, y le agrega un agente en la pestaña **Agente**: el usuario conversa, un
router elige la ruta y los especialistas usan el clasificador (`POST /api/predict`) y el
catálogo como herramientas. Diseño, patrones y matriz de pruebas:
[informe del agente](docs/informe_agente.md). Cómo levantarlo:
[Levantar el agente](#levantar-el-agente).

## Estructura del repositorio

```
src/                    Modelo
  data/                 descarga, catálogo, fragmentos, ruido simulado
  nlp/                  limpieza, normalización, filtrado, vectorización, preprocesador
  models/               KNN, Naive Bayes, líneas base, evaluación, experimentos
  pipeline.py           entrenamiento con un solo comando
backend/                API REST
  app/                  aplicación FastAPI y routers
  tests/                pruebas de la API
frontend/               interfaz en React + Vite
tests/                  pruebas del modelo y del NLP
notebooks/              análisis exploratorio y de errores
data/                   datos crudos y procesados (no se suben a Git)
models/                 modelo entrenado (no se sube a Git)
docs/                   informe técnico y documentación de la API
params.yaml             todos los parámetros del modelo y del NLP
```

## Requisitos

- Python **3.12** (spaCy todavía no garantiza versiones más nuevas)
- Node.js 20.19 o superior, para el frontend
- Docker Desktop, para PostgreSQL
- Git

## Instalación

### Windows (PowerShell)

```powershell
git clone https://github.com/luisfernandoAngulo28/Proyecto-Final-Topicos-musiq-agente.git
cd Proyecto-Final-Topicos-musiq-agente
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
```

Si PowerShell bloquea la activación del entorno, ejecuta una sola vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Linux y macOS

```bash
git clone https://github.com/luisfernandoAngulo28/Proyecto-Final-Topicos-musiq-agente.git
cd Proyecto-Final-Topicos-musiq-agente
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
pip install -e .
```

`pip install -e .` hace que `src` y `backend` se puedan importar desde cualquier
carpeta. Sin ese paso, la API no puede cargar `model.joblib`.

## Comprobar que todo está bien

```bash
ruff check .
pytest
```

## Descargar datos y armar el catálogo

`python -m src.pipeline` lo hace solo si falta `data/processed/fragmentos.csv`. Para hacerlo
por separado, o para rehacer el catálogo si ya existe:

```bash
python -m src.data.fragmentos
```

Necesita internet y hace esto:

1. Baja de [LRCLIB](https://lrclib.net) la letra de las canciones de `canciones_demo` en
   `params.yaml` a `data/raw/canciones_demo.csv`. Son unas 300: LRCLIB limita los pedidos
   seguidos, así que la primera vez puede tardar cerca de una hora. Para sumar una canción al
   catálogo, agrega su título y artista a esa lista.
2. Baja el dataset de Genius a `data/raw/song_lyrics.csv`: completo desde Kaggle si tienes
   `~/.kaggle/kaggle.json` (o `kaggle.json` en la raíz del proyecto, sin subirlo a Git) y, si
   no, las 1000 canciones en español más vistas del espejo público en HuggingFace. Ese espejo
   pesa 9 GB, pero solo se baja lo necesario: revisa sus 32 archivos y luego pide esas letras.
   Tarda unos 20 minutos.
3. Filtra las canciones en español, limpia las marcas de Genius y escribe el catálogo de 500
   canciones (`datos.catalogo`): primero las de `canciones_demo` y después las más vistas, sin
   remixes ni versiones que repitan más de una quinta parte de los versos de otra. Con ellas
   escribe sus fragmentos de 2 líneas y la división 80 / 20 en `data/processed/fragmentos.csv`.

Si LRCLIB no responde, avisa qué canciones faltaron y sigue sin ellas: al volver a correrlo solo
pide esas, porque las letras ya descargadas no se vuelven a pedir. Si HuggingFace no responde,
el comando falla con un mensaje y `python -m src.data.fragmentos --solo-demo` arma el catálogo
únicamente con las canciones de `canciones_demo`.

Las letras y el modelo no se suben a Git. Para no depender de internet el día de una
demostración, guarda una copia de `data/` y `models/` y pégala en el clon antes de empezar.

## Notebooks

`notebooks/01_exploracion.ipynb` explora el catálogo, la limpieza de Genius y las tres pruebas;
`notebooks/02_errores.ipynb` analiza dónde falla el modelo final y por qué. Ábrelos en VS Code
o vuelve a ejecutarlos con:

```bash
jupyter nbconvert --to notebook --execute --inplace notebooks/01_exploracion.ipynb
jupyter nbconvert --to notebook --execute --inplace notebooks/02_errores.ipynb
```

Usa el catálogo real si existe `data/processed/fragmentos.csv`; si no, las canciones
inventadas de `data/ejemplo/`.

## Levantar la API

Desde la raíz del repositorio, con el entorno activado:

```bash
cp .env.example .env              # la primera vez: completa POSTGRES_PASSWORD y JWT_SECRET
docker compose up -d              # PostgreSQL, para las cuentas y el historial
python -m src.pipeline --rapido   # sin --rapido corre los experimentos; la primera vez descarga los datos
uvicorn backend.app.main:app --reload
```

Para probar sin internet, `python -m src.pipeline --rapido --sin-descargar` entrena en segundos
con canciones inventadas.

Si el puerto 5433 está ocupado en tu PC, cambia `POSTGRES_PORT` en `.env`.

La API carga `models/model.joblib` al iniciar (otra ruta con `MODELO_PATH`). Sin modelo,
arranca igual y `/api/predict` responde 503.

- Estado: http://localhost:8000/api/health
- Documentación Swagger: http://localhost:8000/api/docs

Por defecto la API acepta peticiones del frontend en `http://localhost:5173`. Para otros
orígenes, define `CORS_ORIGINS` separados por comas.

## Levantar el frontend

En otra terminal, con la API corriendo:

```bash
cd frontend
npm install
npm run dev
```

Se abre en http://localhost:5173. Usa la API en `http://localhost:8000`; para otra dirección,
define `VITE_API_URL` en `frontend/.env` (plantilla en `frontend/.env.example`).

La búsqueda por voz usa la Web Speech API del navegador: funciona en Chrome y Edge, con
internet, y necesita permiso para usar el micrófono.

## Levantar el agente

1. **Crea una clave de Gemini** en https://aistudio.google.com/apikey y ponla en `.env`:

   ```text
   GEMINI_API_KEY=tu-clave
   ```

   El `.env` no se sube a Git. Sin clave, `/api/agente` responde 503 y el resto funciona igual.
2. **Entrena el modelo y levanta la API y el frontend**, como en las secciones anteriores. El
   agente usa la API como herramienta en `AGENTE_API_URL` (por defecto
   `http://127.0.0.1:8000`), así que la API tiene que estar corriendo con su modelo.
3. **Abre** http://localhost:5173/agente y prueba los pedidos de ejemplo.

El modelo de lenguaje, los límites y los tiempos de espera están en la sección `agente` de
`params.yaml`. Cada ejecución queda en `logs/agente.jsonl` (no se sube a Git); los registros de
los casos de prueba del informe están en las [evidencias](docs/evidencias/).

**Modelo local de respaldo (opcional):** si fallan todos los modelos de Gemini, el agente sigue
con un modelo local en [Ollama](https://ollama.com). Con `modelo_local.activo: true` en
`params.yaml`, descarga el modelo y deja Ollama corriendo:

```bash
ollama pull qwen2.5:3b
ollama serve
```

Sin Ollama, el agente funciona igual con Gemini; solo se pierde ese respaldo.

Para medir el router como un clasificador, con 16 mensajes etiquetados:

```bash
python -m backend.app.agente.evaluar_router            # con Gemini
python -m backend.app.agente.evaluar_router --local    # con el modelo local
```

Las pruebas del agente usan modelos simulados: no necesitan clave, internet ni Ollama.

```bash
python -m pytest backend/tests/test_agente.py backend/tests/test_modelo_gemini.py backend/tests/test_modelo_local.py
```

## Flujo de trabajo

1. Actualiza `main` y crea una rama por tarea:
   `git switch main && git pull && git switch -c feat/knn-coseno`
2. Haz commits pequeños con [Conventional Commits](https://www.conventionalcommits.org/es/)
   en español: `feat(models): KNN con distancia coseno`.
   Tipos: `feat`, `fix`, `chore`, `docs`, `test`, `refactor`.
   Ámbitos: `data`, `nlp`, `models`, `pipeline`, `back`, `front`, `db`, `docs`.
3. Sube la rama y abre un pull request hacia `main` usando la plantilla.
4. Revisión: en la aplicación revisa la pareja; en el modelo, alguien del otro par.
5. Sin `force push` a `main` ni squash de todo el proyecto: se pierde la autoría.

Cada integrante configura su identidad una sola vez, con el mismo correo de su cuenta
de GitHub para que los commits se le atribuyan:

```bash
git config --global user.name "Tu Nombre"
git config --global user.email "tu-correo-de-github@ejemplo.com"
```

## Datos y derechos de autor

Las letras vienen del dataset público
[Genius Song Lyrics with Language Information](https://www.kaggle.com/datasets/carlosgdcj/genius-song-lyrics-with-language-information)
y, las de la demostración, de [LRCLIB](https://lrclib.net). Tienen derechos de autor. Por eso
el repositorio es privado, los datos crudos no se suben a Git (se descargan con un script), la
aplicación nunca muestra la letra completa y el uso es solo académico.

## Equipo

Ver [CONTRIBUCIONES.md](CONTRIBUCIONES.md).
