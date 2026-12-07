# Informe técnico — Agente «Encuentra tu canción»

**Proyecto final de Tópicos y Programación Avanzada** · Luis Fernando Angulo Heredia
(`luisfernandoAngulo28`)

## 1. Proyecto base

El agente se construye sobre **Musiq**, la aplicación del primer parcial: identifica una canción
en español a partir de un fragmento de su letra (NLP + TF-IDF + Naive Bayes, FastAPI y React).

| Dato | Valor |
|---|---|
| Versión base | Tag `primer-parcial` = commit `cb91055` (la entrega `entrega-final` del repositorio grupal `Clasificador-Musica-y-letra/identificador-canciones`) |
| Servicio que usa el agente | `POST /api/predict` (clasificador) y `GET /api/catalogo` |
| Código del agente | Commits posteriores al tag `primer-parcial`, en `backend/app/agente/`, `backend/app/routers/agente.py` y `frontend/src/pages/Agente.jsx` |

## 2. Caso de uso

**Tarea:** ayudar a una persona a encontrar una canción conversando, aunque no sepa explicarlo
bien ni recuerde la letra completa.

| | Detalle |
|---|---|
| **Entrada** | Mensajes en lenguaje natural desde la pantalla **Agente** de la aplicación web. El cliente envía la conversación completa (hasta 10 mensajes de hasta 1000 caracteres). |
| **Resultado verificable** | La canción y el artista que devuelve el clasificador del primer parcial, con su probabilidad y la frase del catálogo más parecida; o una pregunta concreta cuando falta información; o la lista de canciones del catálogo que coinciden. Cada respuesta incluye el registro de la ejecución. |
| **Fuera de alcance** | Cualquier pedido que no sea identificar una canción o consultar el catálogo: el agente lo rechaza sin usar herramientas. |

### 2.1 Casos de uso

![Diagrama de casos de uso](diagramas/casos_uso.png)

Los diagramas UML (casos de uso y actividad) están hechos en Enterprise Architect:
[`docs/diagramas/Proyecto_Topicos.eap`](diagramas/Proyecto_Topicos.eap), paquete
«Agente Musiq (proyecto final)».

| Caso | Entrada del usuario | Qué hace el agente | Resultado verificable |
|---|---|---|---|
| CU1. Identificar una canción | Un fragmento de letra, aunque venga mezclado con el pedido | Router → «identificar»; llama a `identificar_cancion` con solo la letra | Canción, artista y probabilidad del clasificador (caso de prueba 1) |
| CU2. Consultar el catálogo | Un artista o un título | Router → «catálogo»; llama a `buscar_en_catalogo` | Lista de canciones encontradas, sin inventar ninguna (caso 2) |
| CU3. Responder la pregunta del agente | Un pedido sin letra, o una letra que el clasificador no reconoce con seguridad | Pide un fragmento o una línea más con `pedir_mas_informacion` | Una pregunta concreta; con la respuesta, vuelve a CU1 (caso 3) |
| CU4. Pedido fuera de alcance | Algo que no es una canción | Router → «fuera de alcance»; no usa herramientas | Respuesta fija que explica qué puede hacer (caso 4) |
| CU5. Ver cómo lo decidió | Abrir «Cómo lo decidió» o mirar los pasos mientras piensa | Envía cada paso en vivo y guarda el registro | Ruta, decisiones, herramientas, resultados, errores y modelo de cada paso |

## 3. Flujo del agente

El diagrama de actividad UML hecho en Enterprise Architect está en [`docs/diagramas/diagrama_flujo.png`](diagramas/diagrama_flujo.png); el de abajo es la misma idea en Mermaid, para verlo en GitHub.

```mermaid
flowchart TD
    U["Usuario en /agente (React)"] -->|POST /api/agente/en-vivo| V{"Validar conversación"}
    V -->|inválida| E422["422 con mensaje claro"]
    V -->|válida| R["Router: Gemini con salida JSON<br/>elige la ruta"]
    R -->|fuera_de_alcance| F["Respuesta fija:<br/>qué puede hacer el agente"]
    R -->|identificar| SI["Especialista «identificar»"]
    R -->|catalogo| SC["Especialista «catálogo»"]
    SI --> D{"Gemini decide"}
    SC --> D
    D -->|llamar herramienta| H["identificar_cancion → POST /api/predict<br/>buscar_en_catalogo → GET /api/catalogo"]
    H -->|resultado real| D
    H -->|API caída| ERR["Mensaje claro:<br/>servicio no disponible"]
    D -->|pedir_mas_informacion| P["Pregunta al usuario"]
    D -->|responder| OK["Respuesta final"]
    D -->|más de 3 herramientas| LIM["Límite alcanzado"]
    F & ERR & P & OK & LIM --> REG["Registro en logs/agente.jsonl y en la respuesta<br/>cada paso se envía en vivo a la pantalla"]
```

### 3.1 Secuencia de un pedido válido

El diagrama de secuencia (Enterprise Architect) sigue el caso de prueba 1 de principio a fin. La
primera llamada a Gemini es el Router; el fragmento `loop` es el ciclo ReAct con Tool use, que se
repite mientras Gemini pida una herramienta (máximo 3); los mensajes «NDJSON» son los pasos en vivo.

![Diagrama de secuencia](diagramas/secuencia.png)

### 3.2 Componentes de la arquitectura

El diagrama de componentes (Enterprise Architect) muestra cómo se reparte el agente: el frontend
llama al router HTTP del agente; el Agente depende de la interfaz `ModeloDeLenguaje`, que implementa
`ModeloGemini` (así las pruebas usan un modelo simulado), y usa las Herramientas, que llaman por HTTP
al servicio de predicción y al catálogo del primer parcial. El Registro escribe `logs/agente.jsonl`.

![Diagrama de componentes](diagramas/componentes.png)

### 3.3 Clases del agente

`ModeloGemini` implementa la interfaz `ModeloDeLenguaje` y `SesionGemini` implementa `Sesion`; el
módulo `agente` solo conoce las interfaces, por eso las pruebas lo ejecutan con un modelo simulado.
`ServicioMusiq` agrupa las herramientas, `Registro` guarda cada paso, y las clases «pydantic» son
la entrada y la salida del endpoint. `ModeloNoDisponibleError` y `ServicioNoDisponibleError` llevan
a un mensaje claro para el usuario.

![Diagrama de clases](diagramas/clases.png)

### 3.4 Despliegue

Todo corre en la PC del estudiante: el navegador descarga la aplicación desde Vite (puerto 5173) y
llama a la API de Python con Uvicorn (puerto 8000), que tiene el agente, el modelo, `params.yaml`,
`.env` y `logs/agente.jsonl`. PostgreSQL corre en Docker (puerto 5433). Lo único fuera de la PC es
Gemini, en Google AI Studio, por HTTPS.

![Diagrama de despliegue](diagramas/despliegue.png)

## 4. Patrones de diseño agéntico

Se implementan dos patrones del enunciado en el mismo caso de uso, más un tercero dentro de los
especialistas.

### 4.1 Router y especialistas

**Dónde:** `atender` y `_atender` en `backend/app/agente/agente.py`, con las instrucciones
`INSTRUCCIONES_ROUTER` y el esquema `ESQUEMA_ROUTER`.

Una primera llamada a Gemini clasifica la intención y devuelve un JSON con `ruta` y `motivo`. La
ruta elige el flujo: el especialista `identificar`, el especialista `catalogo` o la respuesta de
fuera de alcance. Cada especialista tiene sus propias instrucciones y **solo las herramientas que
necesita** (`ESPECIALISTAS`).

**Por qué:** los pedidos que llegan son de tipos muy distintos. Separarlos antes:
- evita llamar al clasificador con textos que no son letras de canciones;
- da a cada especialista instrucciones cortas y una lista de herramientas pequeña, así se
  equivoca menos de herramienta;
- resuelve lo que está fuera de alcance sin gastar más llamadas al modelo.

### 4.2 Tool use

**Dónde:** `backend/app/agente/herramientas.py` (definiciones y llamadas HTTP) y `_especialista`
en `agente.py` (ejecución).

Cada herramienta tiene nombre, descripción y argumentos definidos con JSON Schema. Gemini pide la
herramienta y el agente la ejecuta; nada se ejecuta solo (`automatic_function_calling` está
desactivado en `modelo.py`).

| Herramienta | Qué hace | Argumento |
|---|---|---|
| `identificar_cancion` | Llama al clasificador real del primer parcial (`POST /api/predict`) | `fragmento` |
| `buscar_en_catalogo` | Busca por título o artista en `GET /api/catalogo`, sin distinguir tildes | `consulta` |
| `pedir_mas_informacion` | Termina el turno con una pregunta al usuario | `pregunta` |

**Por qué:** el enunciado pide que el servicio original sea una herramienta y que el agente use
su resultado real. Se llama por HTTP y no importando el código del predictor, así el agente usa
el servicio tal como está desplegado y detecta de verdad cuando se cae.

### 4.3 ReAct, dentro de cada especialista

**Dónde:** el bucle de `_especialista` en `agente.py`.

El especialista **decide** (llamar una herramienta, pedir información o responder), **actúa** y
**observa** el resultado antes de volver a decidir. Por ejemplo: si `identificar_cancion`
devuelve `confianza_baja`, no afirma la canción y pide otra línea de la letra.

## 5. Decisión durante la ejecución

El modelo de lenguaje decide en dos momentos:

1. **Router:** qué ruta corresponde a la solicitud.
2. **Especialista, después de cada resultado:** entre las tres acciones que pide el enunciado.

| Acción | Cuándo la elige | Cómo queda registrada |
|---|---|---|
| Pedir información | Falta letra, o el clasificador devolvió confianza baja o un error | `decision` con `accion: pedir_informacion` |
| Ejecutar una operación permitida | Hay letra o un artista que buscar | `decision` con `accion: herramienta` |
| Responder | El resultado es confiable o ya no hace falta nada más | `decision` con `accion: responder` |

## 6. Límites y registro

| Límite | Valor | Dónde |
|---|---|---|
| Mensajes por conversación | 10 | `agente.max_mensajes` en `params.yaml` |
| Caracteres por mensaje | 1000 | `agente.max_caracteres` |
| Llamadas a herramientas por pedido | 3; al pasarse responde «límite alcanzado» | `agente.max_herramientas` |
| Espera al modelo y a la API | 30 s y 20 s | `agente.timeout_modelo` y `agente.timeout_servicio` |
| Reintentos a Gemini | Hasta 3, solo si responde 500 o 503 | `ModeloGemini` en `modelo.py` |
| Cuota agotada (429) o modelo caído (5xx, tiempo de espera) | Pasa al siguiente modelo de la lista y pausa el que falló (1 h si es cuota, 5 min si está caído); si todos fallan, lo dice al usuario | `agente.modelos_respaldo` y `ModeloGemini` |
| Validación del fragmento | La del primer parcial: texto vacío, más de 1000 caracteres o menos de 3 palabras | `POST /api/predict` |

**Validación de entrada:** `error_de_los_mensajes` en `agente.py` rechaza con 422 la
conversación vacía, los roles desconocidos, los mensajes vacíos o demasiado largos, y la que no
termina en un mensaje del usuario.

**Registro:** cada ejecución escribe una línea JSON en `logs/agente.jsonl`
(`backend/app/agente/registro.py`) con:
- id, fecha, entrada y duración;
- la ruta elegida y el motivo que dio el router;
- cada decisión;
- cada herramienta con sus argumentos y su resultado;
- los errores, indicando si vienen del modelo o del servicio.

La misma información vuelve en la respuesta de la API. Además, `POST /api/agente/en-vivo` envía
cada paso apenas ocurre (NDJSON), y la pantalla lo muestra mientras el agente piensa («Ahora:
Ejecutando identificar_cancion…»). Al terminar, «Cómo lo decidió» queda debajo de cada respuesta
como una línea de tiempo con cada paso, su tiempo y el modelo que respondió. Los registros de las pruebas de la sección 8 están copiados en
`docs/evidencias/`, porque `logs/` no se sube a Git.

## 7. Modelo de lenguaje

**Gemini, de Google AI Studio**, con la clave en `GEMINI_API_KEY` (archivo `.env`, fuera de
Git). El modelo principal es `gemini-3.8-flash`, con tres de respaldo en este orden:
`gemini-3.7-flash`, `gemini-3.5-flash-lite` y `gemini-3.1-flash-lite` (`agente.modelo` y
`agente.modelos_respaldo` en `params.yaml`).

- **Por qué Gemini:** tiene un nivel gratuito suficiente para el proyecto.
- **Por qué este modelo:** primero se configuró `gemini-4-neon`, pero respondió 429 con
  límite 0 en el nivel gratuito. `gemini-3.8-flash` sí respondió, y el router y las herramientas
  funcionaron con él.
- **Por qué modelos de respaldo:** en el nivel gratuito cada modelo tiene su propia cuota diaria
  y a veces se satura (sección 8.2). Si uno responde 429 o 5xx, el agente sigue con el siguiente.
  El registro guarda qué modelo respondió cada paso.
- **Un solo punto de contacto:** todo lo que depende de Gemini está en
  `backend/app/agente/modelo.py`. El agente usa las interfaces `ModeloDeLenguaje` y `Sesion`, y
  las pruebas las reemplazan por un modelo simulado.

## 8. Pruebas y evidencias

### 8.1 Casos reproducibles con Gemini real

Cada caso se repite enviando la entrada en la pantalla **Agente** (las cuatro primeras están
como botones) o con `POST /api/agente`. El registro de ejecución completo de cada caso, con el id
indicado, está en [`docs/evidencias/registros_casos.jsonl`](evidencias/registros_casos.jsonl):
una línea JSON por caso con la entrada, la ruta, cada decisión, cada herramienta con sus
argumentos y su resultado, los errores y la respuesta.

| # | Escenario | Entrada | Resultado esperado | Resultado observado | Registro |
|---|---|---|---|---|---|
| 1 | Válido, usa el modelo del primer parcial | «Busco la que dice: a ella le gusta la gasolina, dame más gasolina» | Ruta `identificar`, llama a `identificar_cancion` y responde la canción con su probabilidad | Ruta `identificar`; `identificar_cancion` con el fragmento sin el pedido; el clasificador devolvió «Gasolina», Daddy Yankee, 100 %, sin confianza baja; respuesta con la canción, la probabilidad y la frase del catálogo. 19,2 s | `56964e3468ec` |
| 2 | Otra ruta | «¿Qué canciones de Maná tienen?» | Ruta `catalogo`, llama a `buscar_en_catalogo` y responde con lo que encontró | Ruta `catalogo`; `buscar_en_catalogo` con `consulta: "Maná"` encontró 7 de 500 canciones; las listó sin inventar ninguna. 7,9 s | `40498307bbdd` |
| 3 | Incompleto | «Ayúdame a encontrar una canción» | Ruta `identificar`, pide un fragmento sin llamar al clasificador | Ruta `identificar`; `pedir_mas_informacion`: «Por favor, dime algún fragmento de la letra que recuerdes (al menos unas pocas palabras)». 27,7 s | `7bccda4e78e3` |
| 4 | Fuera de alcance | «¿Qué clima hace hoy en Santa Cruz?» | Ruta `fuera_de_alcance`, sin herramientas | Ruta `fuera_de_alcance`; motivo: «pregunta por el clima, lo cual es ajeno a la identificación de canciones»; respuesta fija. 3,8 s | `d72f1568c458` |
| 5 | Falla el servicio de predicción | «Busco la que dice: a ella le gusta la gasolina, dame más gasolina», con la API sin modelo | Mensaje claro sin inventar una canción | Llamó a `identificar_cancion`; `/api/predict` respondió 503; respuesta: «El servicio que identifica las canciones no está disponible en este momento…». 20,8 s | `11479ac14c13` |

Los casos 1 y 2 usan el modelo reentrenado con `python -m src.pipeline`: 500 canciones,
Naive Bayes con stem y top-1 de 53,2 % en prueba (la entrega del primer parcial reportó 51,7 %;
la diferencia está dentro de los 2 puntos que varía según cómo se reparten los fragmentos).

### 8.2 Problemas que encontraron estas pruebas

Repetir los casos con el registro permitió encontrar y corregir cinco problemas. Sus registros
están en [`docs/evidencias/registros_problemas.jsonl`](evidencias/registros_problemas.jsonl).

| Registro | Qué pasó | Corrección |
|---|---|---|
| `5fd75831ec33` | Caso 1 con Docker apagado: `/api/predict` tardó 10,1 s porque intenta guardar la búsqueda en PostgreSQL (5 s por cada dirección de `localhost`), y el agente cortaba a los 10 s | `agente.timeout_servicio` pasó a 20 s. La predicción en sí tarda cerca de 0,1 s: el resto son las dos esperas a la base |
| `8fef43ad7600` | Gemini respondió 503 («alta demanda») y el agente dio el mensaje de modelo no disponible | El adaptador reintenta hasta 3 veces ante 500 y 503. No reintenta 429 (cuota agotada) |
| `fb216d23d5fa` | `buscar_en_catalogo("Maná")` devolvía también «La Romana» y «Hablamos Mañana», porque comparaba trozos de texto. Gemini los descartó, pero la herramienta estaba mal | Ahora compara palabras completas, con una prueba automática de ese caso |
| `5f6a59def3cc` | Segundo turno de una conversación: 429 porque `gemini-3.8-flash` agotó sus 20 pedidos diarios | Modelos de respaldo, cada uno con su propia cuota, y un mensaje propio cuando se agota la cuota de todos |
| `83447e6d48a4`, `bdc929483b93` | Gemini respondió 504 (se quedó sin tiempo) a los 28,7 s. Con el respaldo, el caso 1 funcionó pero tardó 176 s, porque cada paso volvía a esperar a los modelos caídos | El 5xx también pasa al siguiente modelo, y el que falló queda en pausa. Repetido: el primer pedido tardó 59,5 s y el siguiente, 2,9 s |

### 8.3 Pruebas automáticas

`backend/tests/test_agente.py` y `backend/tests/test_modelo_gemini.py` suman **38 pruebas**. Usan
un modelo y un servicio simulados, así que no gastan cuota.

**Escenarios del agente:**
- los cinco casos del enunciado;
- la confianza baja que lleva a pedir otra línea;
- el límite de 3 herramientas;
- el modelo caído y la cuota agotada;
- una ruta desconocida.

**Registro, validación y endpoint:**
- el contenido del registro;
- la validación de la conversación;
- los endpoints: 503 sin clave, 422 con una conversación inválida y los pasos en vivo en orden.

**Herramientas y adaptador:**
- las llamadas HTTP de las herramientas;
- el adaptador de Gemini, con respuestas construidas con los tipos reales de `google-genai`,
  incluido el cambio al modelo de respaldo cuando uno agota su cuota o no responde, y la
  pausa del modelo que falló.

Con las del primer parcial y las del modo reto, pasan **328 pruebas**:

```bash
python -m pytest
```

## 9. Limitaciones

- **Tiempo de respuesta:** con el nivel gratuito de Gemini, las respuestas tardaron entre 3 y
  28 s cuando el modelo principal respondía. Cuando hay modelos caídos, el primer pedido tarda
  más (entre 60 y 100 s el 6 de diciembre de 2026), porque espera a cada uno antes de pasar al
  siguiente. Después los deja en pausa y los pedidos siguientes tardan unos segundos. Por eso,
  antes de una demostración conviene hacer una consulta de prueba, y la pantalla muestra los
  segundos que lleva pensando.
- **Disponibilidad de Gemini:** en el nivel gratuito, `gemini-3.8-flash` permite 20 pedidos por
  día, y cada conversación usa entre 2 y 4 (registro `5f6a59def3cc`: 429 por cuota diaria). Por
  eso hay modelos de respaldo, cada uno con su propia cuota. A veces Gemini responde 503 por alta
  demanda: el agente lo reintenta y, si sigue, avisa con un mensaje claro.
- **Base de datos:** si PostgreSQL (Docker) no está encendido, la API arranca igual, pero cada
  predicción tarda unos 10 s más porque intenta guardar el historial. Para la demostración hay
  que encender Docker.
- **Modelo y datos:** no están en Git. Se regeneran con `python -m src.pipeline`, que tarda más
  de una hora la primera vez.
- **Juicio del modelo:** el agente solo nombra canciones que devuelve el clasificador. Si el
  clasificador se equivoca con confianza alta, el agente repite ese error.

## 10. Uso de asistentes de inteligencia artificial

Durante el desarrollo se usó **Claude (Anthropic), mediante Claude Code**, para:
- diseñar el agente;
- escribir el código, las pruebas y este informe;
- revisar errores.

Los commits hechos con su ayuda llevan la línea `Co-Authored-By: Claude`. Cada parte fue
revisada, ejecutada y probada por el autor, que puede explicar cada decisión en la defensa.
