# API del identificador de canciones

API REST con FastAPI. Todas las rutas empiezan con `/api`.

- Documentación interactiva (Swagger): `http://localhost:8000/api/docs`
- Esquema OpenAPI: `http://localhost:8000/api/openapi.json`

```bash
python -m src.pipeline --rapido        # crea models/model.joblib
uvicorn backend.app.main:app --reload
```

## Resumen

| Método | Ruta | Sesión | Para qué |
|---|---|---|---|
| GET | `/api/health` | no | Estado del servicio y del modelo cargado |
| POST | `/api/predict` | opcional | Identifica la canción de un fragmento |
| POST | `/api/predict/batch` | opcional | Identifica varios fragmentos desde un archivo |
| GET | `/api/catalogo` | no | Canciones que el modelo puede reconocer |
| GET | `/api/metrics` | no | Resultados del entrenamiento para el panel de métricas |
| POST | `/api/auth/registro` | no | Crea una cuenta (Backend 1) |
| POST | `/api/auth/login` | no | Inicia sesión (Backend 1) |
| GET | `/api/auth/yo` | sí | Usuario de la sesión actual (Backend 1) |
| GET | `/api/historial` | sí | Búsquedas del usuario (Backend 1) |
| PUT | `/api/historial/{busqueda_id}/respuesta` | sí | Responde «¿Era esta?» (Backend 1) |
| POST | `/api/agente` | no | Agente de IA del proyecto final (ver el [informe del agente](informe_agente.md)) |
| POST | `/api/agente/en-vivo` | no | El mismo agente, enviando cada paso apenas ocurre (NDJSON) |
| GET | `/api/reto` | no | Preguntas del modo reto «¿Qué canción es?» |
| POST | `/api/retos` | opcional | Guarda el resultado de un reto y suma XP |
| GET | `/api/progreso` | sí | XP, racha y misiones del día |
| GET | `/api/clasificacion` | opcional | Usuarios con más XP |

**Sesión:** el token de `/api/auth/login` va en la cabecera
`Authorization: Bearer <token>`. En `/api/predict` es opcional: sin token la búsqueda
funciona igual; con token, además queda en el historial del usuario.

## Errores

| Código | Cuándo | Cuerpo |
|---|---|---|
| 401 | Falta el token, venció o es inválido | `{"detail": "..."}` |
| 404 | No existe lo pedido (por ejemplo, métricas antes de entrenar) | `{"detail": "..."}` |
| 422 | El texto o el archivo no cumplen las reglas | `{"detail": "mensaje para el usuario"}` |
| 503 | No hay modelo cargado, o la base de datos no está disponible | `{"detail": "..."}` |

Los 422 de las reglas de abajo traen un `detail` de texto, listo para mostrar. Los 422 de
formato del JSON (por ejemplo, un `origen` que no existe) siguen el formato de FastAPI:
`detail` es una lista de errores.

## GET /api/health

```json
{"estado": "ok", "version": "0.1.0", "modelo": "naive_bayes",
 "entrenado_en": "2026-10-31", "canciones": 6}
```

Sin modelo cargado, `modelo` y `entrenado_en` son `null` y `canciones` es 0.

## POST /api/predict

**Pedido**

```json
{"texto": "[Coro] Guardé tu risa en una caja azul, yeah", "origen": "voz"}
```

- `texto`: el fragmento, escrito o transcrito.
- `origen`: `"texto"` (por defecto) o `"voz"`.

**Reglas del texto** (422 con estos mensajes; los límites están en `params.yaml`):

| Caso | `detail` |
|---|---|
| Vacío o solo espacios | El texto está vacío |
| Más de 1000 caracteres | El texto supera los 1000 caracteres |
| Menos de 3 palabras (los emojis no cuentan) | Escribe al menos 3 palabras |

**Respuesta 200**

```json
{
  "busqueda_id": 12,
  "titulo": "Ventana Azul",
  "artista": "Mara Sol",
  "probabilidad": 0.9,
  "candidatas": [
    {"titulo": "Ventana Azul", "artista": "Mara Sol", "probabilidad": 0.9},
    {"titulo": "Luz de Domingo", "artista": "Los Faros", "probabilidad": 0.03}
  ],
  "frase": "guardé tu risa en una caja azul\ny la escondí debajo de la cuna",
  "confianza_baja": false,
  "pasos": {
    "original": "[Coro] Guardé tu risa en una caja azul, yeah",
    "limpio": "  Guardé tu risa en una caja azul, yeah",
    "normalizado": "guardé tu risa en una caja azul, yeah",
    "tokens": ["guardé", "tu", "risa", "en", "una", "caja", "azul", "yeah"],
    "sin_stopwords": ["guardé", "tu", "risa", "en", "una", "caja", "azul"],
    "raices": ["guardar", "tu", "risa", "en", "uno", "caja", "azul"],
    "final": "guardar tu risa en uno caja azul"
  }
}
```

- `candidatas`: las 5 más probables, de mayor a menor. La primera es la misma canción de
  `titulo`; la pantalla de resultado muestra las otras 4 como «Otras candidatas».
- `frase`: el fragmento de la canción elegida que más se parece al texto (similitud
  coseno). Nunca se devuelve la letra completa. Es `null` si el texto no comparte ninguna
  palabra con esa canción.
- `confianza_baja`: `true` si `probabilidad` está por debajo de
  `api.umbral_confianza_baja` o si ningún fragmento del catálogo se parece al texto más que
  `api.umbral_parecido` (`params.yaml`). La interfaz muestra «no la reconozco» y las candidatas.
- `pasos`: el preprocesamiento paso a paso, para la vista Analizar.
- `busqueda_id`: el id con que se guardó la búsqueda, para responder «¿Era esta?». Es
  `null` si la base de datos no está disponible: la canción se devuelve igual.

## POST /api/predict/batch

Formulario `multipart/form-data` con el campo `archivo`:

- `.txt`: un fragmento por línea; las líneas vacías se saltan.
- `.csv`: una columna `texto` (puede haber otras columnas).

**Reglas del archivo** (422; el archivo entero se rechaza):

| Caso | `detail` |
|---|---|
| No es .csv ni .txt | El archivo debe ser .csv o .txt |
| Más de 1024 KB | El archivo supera los 1024 KB |
| No está en UTF-8 | El archivo debe estar en UTF-8 |
| El .csv no tiene la columna `texto` | El .csv necesita una columna «texto» |
| El .csv está mal formado | El .csv no tiene un formato válido |
| No tiene fragmentos | El archivo no tiene fragmentos |
| Más de 500 filas | El archivo supera las 500 filas |

Si el archivo es válido, la respuesta es **200** aunque alguna fila tenga error: esa fila
lleva `estado: "error"` y su mensaje, y las demás se buscan igual. Cada fila buscada se
guarda en el historial con `origen: "archivo"`.

```json
{
  "archivo": "frases.txt",
  "total": 2,
  "encontradas": 1,
  "con_error": 1,
  "filas": [
    {"fila": 1, "texto": "guardé tu risa en una caja azul", "titulo": "Ventana Azul",
     "artista": "Mara Sol", "probabilidad": 0.9, "estado": "encontrada", "error": null},
    {"fila": 2, "texto": "te quiero", "titulo": null, "artista": null,
     "probabilidad": null, "estado": "error", "error": "Escribe al menos 3 palabras"}
  ]
}
```

`estado` es `"encontrada"`, `"confianza_baja"` o `"error"`. `fila` es el número de línea
del archivo (en un .csv, sin contar la cabecera).

## GET /api/catalogo

```json
{"total": 6, "canciones": [{"titulo": "Calle Sin Nombre", "artista": "Los Faros"}]}
```

Ordenado por artista y título.

## GET /api/metrics

Devuelve `models/metrics.json`, que escribe `python -m src.pipeline`, más el acierto con
usuarios reales. 404 si todavía no se entrenó.

```json
{
  "modelo": "knn",
  "entrenado_en": "2026-10-31",
  "modo": "completo",
  "datos": "reales",
  "canciones": 500,
  "fragmentos": {"train": 8000, "test": 2000},
  "prueba_limpia": {"top1": 0.0, "top5": 0.0, "artista": 0.0},
  "prueba_con_errores": {"top1": 0.0, "top5": 0.0, "artista": 0.0},
  "lineas_base": {
    "siempre_la_misma": {"top1": 0.0, "top5": 0.0, "artista": 0.0},
    "busqueda_literal": {"top1": 0.0, "top5": 0.0, "artista": 0.0}
  },
  "variantes": [
    {"reduccion": "lema", "stopwords": "muletillas", "analyzer": "word",
     "ngram_range": [1, 2], "modelo": "knn",
     "parametros": {"n_neighbors": 5, "weights": "distance"},
     "top1_cv": 0.0}
  ],
  "usuarios_reales": {"respuestas": 0, "acierto": null, "por_origen": {}}
}
```

- `modo`: `"completo"` (con experimentos) o `"rapido"` (`--rapido`, sin `variantes`).
- `datos`: `"reales"` o `"ejemplo"` (canciones inventadas, solo para desarrollo).
- `prueba_con_errores`: los mismos fragmentos de `prueba_limpia`, con palabras de menos,
  sin tildes y con letras cambiadas (`src/data/ruido.py`).
- `lineas_base`: predecir siempre la canción con más fragmentos y buscar por palabras en
  común, medidas con la misma prueba que `prueba_limpia`.
- `variantes`: las 12 variantes de NLP por modelo, de mayor a menor acierto top-1 en
  validación cruzada. `analyzer` es `"word"` (n-gramas de palabras) o `"char_wb"` (de
  caracteres).
- `usuarios_reales`: porcentaje de respuestas «Sí, era esta», en total y por origen; es
  `null` si la base de datos no está disponible.

Las cifras del ejemplo son ilustrativas: los valores reales salen del entrenamiento.

## Cuentas e historial (Backend 1)

**POST /api/auth/registro** → 201

```json
{"nombre": "Ana", "correo": "ana@ejemplo.com", "contrasena": "al menos 8"}
```

**POST /api/auth/login** → 200

```json
{"correo": "ana@ejemplo.com", "contrasena": "al menos 8"}
```

Los dos devuelven el token, que vence a las 8 horas:

```json
{"access_token": "eyJ...", "token_type": "bearer", "expira_en_horas": 8,
 "usuario": {"id": 1, "nombre": "Ana", "correo": "ana@ejemplo.com",
             "creado_en": "2026-10-31T16:42:00Z"}}
```

409 si el correo ya existe; 401 «Correo o contraseña incorrectos» en el login.

**GET /api/auth/yo** devuelve `usuario`; sirve para saber si el token sigue vigente.

**GET /api/historial?filtro=todas&limite=20&desde=0**

- `filtro`: `todas`, `texto`, `voz`, `archivo`, `acerto`, `no_era` o `sin_responder`.
- `limite`: de 1 a 100. `desde`: para paginar.

```json
{"resumen": {"total": 5, "con_respuesta": 4, "acertadas": 3},
 "total_filtrado": 5,
 "busquedas": [{"id": 12, "fragmento": "...", "origen": "voz", "titulo": "...",
                "artista": "...", "probabilidad": 0.82, "frase": "...",
                "candidatas": [], "modelo": "knn", "respuesta": true,
                "respondida_en": "...", "creado_en": "..."}]}
```

**PUT /api/historial/{busqueda_id}/respuesta** — botón «¿Era esta?»

```json
{"era_esta": true}
```

Devuelve la búsqueda actualizada. Se puede volver a responder para corregir. 404 si la
búsqueda no existe o es de otro usuario.

## Juego: reto, XP, racha, misiones y clasificación

El XP no se guarda aparte: se calcula con las búsquedas (10 XP cada una), las respuestas a
«¿Era esta?» (5 XP) y los retos (10 XP por acierto). Los días se cuentan con la hora de
Bolivia (UTC-4).

**GET /api/reto** — 10 fragmentos del catálogo, cada uno con 4 canciones. Las opciones
incorrectas son las que el clasificador considera más parecidas al fragmento, y se evitan los
fragmentos que dicen el título. 503 si el modelo no está cargado.

```json
{"preguntas": [{"fragmento": "...", "correcta": 2,
                "opciones": [{"titulo": "...", "artista": "..."}, ...]}],
 "xp_por_acierto": 10}
```

**POST /api/retos** — `{"aciertos": 7, "total": 10}` (de 0 a 20 y sin superar el total; si
no, 422). Sin cuenta devuelve el XP pero no lo guarda:

```json
{"xp": 70, "guardado": true}
```

**GET /api/progreso** (sesión obligatoria)

```json
{"xp": 170, "racha": 3, "activo_hoy": true,
 "misiones": [{"id": "identificar", "titulo": "Identifica 3 canciones", "meta": 3,
               "actual": 3, "completa": true}, ...]}
```

La racha cuenta los días seguidos con alguna búsqueda, respuesta o reto. Si hoy todavía no
hubo actividad, sigue viva con la de ayer. Las misiones del día son `identificar`,
`responder` y `reto`.

**GET /api/clasificacion?limite=10** — muestra solo el nombre y la inicial del apellido.

```json
{"usuarios": [{"posicion": 1, "nombre": "Ana P.", "xp": 170, "soy_yo": true}],
 "mi_posicion": 1}
```

## Agente en vivo

**POST /api/agente/en-vivo** recibe lo mismo que `POST /api/agente` (`{"mensajes": [...]}`)
y responde `application/x-ndjson`: una línea JSON por evento, apenas ocurre. La pantalla
**Agente** la usa para mostrar qué está haciendo el agente mientras Gemini piensa.

```text
{"evento": "paso", "paso": {"tipo": "router", "segundos": 0.89, "ruta": "identificar", ...}}
{"evento": "paso", "paso": {"tipo": "decision", "accion": "herramienta", ...}}
{"evento": "paso", "paso": {"tipo": "herramienta", "nombre": "identificar_cancion", ...}}
{"evento": "fin", "respuesta": {...la misma respuesta de POST /api/agente...}}
```

Si algo falla sin respuesta, la última línea es `{"evento": "error", "detalle": "..."}`. Una
conversación inválida responde 422 antes de empezar, igual que `POST /api/agente`.
