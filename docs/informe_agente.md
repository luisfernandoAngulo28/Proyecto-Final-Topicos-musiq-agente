# Informe técnico — Agente «Encuentra tu canción»

**Proyecto final de Tópicos y Programación Avanzada** · Luis Fernando Angulo Heredia
(`luisfernandoAngulo28`)

## Proceso de desarrollo (PUDS)

El trabajo siguió el Proceso Unificado de Desarrollo de Software: guiado por casos de uso, centrado
en la arquitectura e iterativo. Los diagramas UML están en Enterprise Architect
([`docs/diagramas/Proyecto_Topicos.eap`](diagramas/Proyecto_Topicos.eap)).

| Flujo de trabajo | Artefactos | Dónde está |
|---|---|---|
| Requisitos | Caso de uso, diagrama de casos de uso y casos de uso expandidos CU1 a CU5 | §2, §2.1 y §2.2 |
| Análisis | Diagrama de actividad del flujo y diagrama de secuencia del caso de prueba 1 | §3 y §3.1 |
| Diseño | Patrones agénticos, diagramas de componentes, de clases y de despliegue | §3.2 a §3.4 y §4 |
| Implementación | Código del agente, integración, decisión del modelo, límites, registro e instalación | §5 a §7 y README |
| Pruebas | Matriz de 5 casos con Gemini real, registros de ejecución, evaluación del router, prueba con el modelo local y 349 pruebas automáticas | §8 |

**Iteraciones:** (1) agente con router, especialistas y herramientas; (2) límites, validación y
registro con los 5 casos de prueba; (3) fallos reales encontrados en las pruebas (tiempos de espera,
cuota y saturación de Gemini, búsqueda por palabras completas); (4) pasos en vivo, «Cómo lo decidió»
y mejoras de la interfaz; (5) modelo local de respaldo con Ollama, probado con los mismos 5 casos;
(6) ideas del material del curso: confianza del router con umbral, evaluación del router como
clasificador y uso de tokens por ejecución.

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

### 2.2 Casos de uso expandidos

#### CU1. Identificar una canción con un fragmento de letra

- **Actores:** Principal: Usuario. Secundarios: Gemini y el servicio de predicción del primer parcial.
- **Propósito:** Saber el título y el artista de una canción a partir de un fragmento de su letra.
- **Precondiciones:** La API y el frontend están encendidos, el modelo del primer parcial está cargado y GEMINI_API_KEY está configurada.
- **Flujo principal:**
  1. El usuario escribe o dicta en la pestaña Agente un mensaje con parte de la letra.
  2. La pantalla envía la conversación a POST /api/agente/en-vivo.
  3. La API valida la conversación: roles, hasta 10 mensajes y 1000 caracteres.
  4. El router (Gemini) clasifica la intención como «identificar» y explica el motivo.
  5. El especialista decide llamar a identificar_cancion con solo la parte que es letra.
  6. El agente llama a POST /api/predict y recibe título, artista, probabilidad y frase parecida.
  7. Gemini observa el resultado y decide responder.
  8. El agente responde con la canción; la pantalla muestra la tarjeta del clasificador y «Cómo lo decidió».
  9. La ejecución queda en logs/agente.jsonl.
- **Flujos alternativos:**
  - 3a. La conversación no es válida: responde 422 con un mensaje claro.
  - 4b. El router no está seguro (confianza menor a 0,6): no adivina y pide una aclaración.
  - 5a. El pedido no trae letra: el agente pide un fragmento (CU3).
  - 6a. El clasificador devuelve confianza baja o el fragmento tiene menos de 3 palabras: no afirma la canción y pide otra línea (CU3).
  - 6b. El servicio de predicción no responde: «El servicio que identifica las canciones no está disponible en este momento».
  - 4a/7a. Gemini no responde o agotó su cuota: prueba los modelos de respaldo; si todos fallan, lo dice con un mensaje claro.
  - 5b. Ya usó 3 herramientas: informa que alcanzó el límite.
- **Postcondiciones:** El usuario recibe una canción que devolvió el clasificador, nunca una inventada por el modelo de lenguaje, y la ejecución queda registrada.
- **Verificación:** Casos de prueba 1 y 5.

#### CU2. Consultar las canciones de un artista en el catálogo

- **Actores:** Principal: Usuario. Secundarios: Gemini y el catálogo del primer parcial.
- **Propósito:** Saber qué canciones de un artista, o con cierto título, reconoce el sistema.
- **Precondiciones:** Las mismas que CU1.
- **Flujo principal:**
  1. El usuario pregunta por un artista o un título.
  2. La pantalla envía la conversación y la API la valida.
  3. El router clasifica la intención como «catálogo».
  4. El especialista llama a buscar_en_catalogo con el artista o el título.
  5. La herramienta consulta GET /api/catalogo y compara palabras completas, sin tildes.
  6. Gemini responde con la lista encontrada (hasta 10 canciones).
- **Flujos alternativos:**
  - 5a. No hay coincidencias: lo dice sin inventar canciones.
  - 5b. El servicio no responde: mensaje claro de servicio no disponible.
- **Postcondiciones:** La lista contiene solo canciones que están en el catálogo.
- **Verificación:** Caso de prueba 2.

#### CU3. Responder la pregunta del agente cuando falta información

- **Actores:** Principal: Usuario. Secundario: Gemini.
- **Propósito:** Completar la información que el agente necesita para identificar la canción.
- **Precondiciones:** El pedido no trae letra suficiente, o el clasificador devolvió confianza baja (extiende a CU1).
- **Flujo principal:**
  1. El especialista decide pedir_mas_informacion.
  2. La pantalla muestra la pregunta, por ejemplo «dime algún fragmento de la letra que recuerdes».
  3. El usuario responde con más letra.
  4. La conversación completa vuelve al agente y continúa en CU1 desde el paso 2.
- **Flujos alternativos:**
  - 3a. El usuario cambia de tema: el router elige la ruta que corresponda.
  - 3b. La conversación supera 10 mensajes: la pantalla envía los últimos 10.
- **Postcondiciones:** El agente no afirmó una canción dudosa: primero pidió más información.
- **Verificación:** Caso de prueba 3.

#### CU4. Recibir el aviso de pedido fuera de alcance

- **Actores:** Principal: Usuario. Secundario: Gemini (solo el router).
- **Propósito:** Que el agente aclare qué puede hacer cuando le piden otra cosa.
- **Precondiciones:** Las mismas que CU1.
- **Flujo principal:**
  1. El usuario pide algo ajeno a las canciones, por ejemplo el clima.
  2. La API valida la conversación.
  3. El router clasifica la intención como «fuera de alcance» y explica el motivo.
  4. El agente responde con un mensaje fijo: identifica canciones y consulta el catálogo.
- **Flujos alternativos:**
  - 3a. El router devuelve una ruta desconocida: se trata como fuera de alcance.
  - 3b. El mensaje no dice qué quiere (por ejemplo «hola»): el router da confianza baja y el agente pide una aclaración en lugar de la respuesta fija.
- **Postcondiciones:** No se ejecutó ninguna herramienta; el registro guarda la ruta y el motivo.
- **Verificación:** Caso de prueba 4.

#### CU5. Ver cómo lo decidió (pasos en vivo y registro)

- **Actores:** Principal: Usuario.
- **Propósito:** Comprobar de dónde salió la respuesta del agente.
- **Precondiciones:** Hay un pedido en curso o una respuesta del agente en la pantalla.
- **Flujo principal:**
  1. Mientras el agente trabaja, la pantalla muestra cada paso que llega en vivo y qué hace ahora.
  2. Al terminar, el usuario abre «Cómo lo decidió» debajo de la respuesta.
  3. Ve la línea de tiempo: router con su motivo, decisiones, herramientas con argumentos y resultado, errores, modelo de Gemini y tiempo de cada paso.
- **Flujos alternativos:**
  - 1a. La conexión se corta antes de terminar: la pantalla lo avisa y ofrece Reintentar.
- **Postcondiciones:** El mismo registro, con el mismo id, está en logs/agente.jsonl.
- **Verificación:** Todos los casos: cada uno tiene su registro en docs/evidencias/.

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

Una primera llamada al modelo clasifica la intención y devuelve un JSON con `ruta`, `motivo` y
`confianza` (de 0 a 1). Si la confianza no llega al umbral (0,6 en `agente.umbral_router`), el
router **no adivina**: pide una aclaración sin usar herramientas, como en el ejemplo de router del
curso. La ruta elige el flujo: el especialista `identificar`, el especialista `catalogo` o la respuesta de
fuera de alcance. Cada especialista tiene sus propias instrucciones y **solo las herramientas que
necesita** (`ESPECIALISTAS`).

**Por qué:** los pedidos que llegan son de tipos muy distintos. Separarlos antes:
- evita llamar al clasificador con textos que no son letras de canciones;
- da a cada especialista instrucciones cortas y una lista de herramientas pequeña, así se
  equivoca menos de herramienta;
- resuelve lo que está fuera de alcance sin gastar más llamadas al modelo;
- se puede medir como un clasificador, con casos etiquetados (§8.4).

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

### 4.4 Cuándo no usar estos patrones

| Patrón | No conviene cuando… | En este proyecto |
|---|---|---|
| Router y especialistas | Hay un solo tema y pocas herramientas; o los pedidos mezclan varias áreas y un router de una sola etiqueta deja una sin atender | Hay dos tareas distintas (identificar y catálogo) más lo que está fuera de alcance, y cada pedido trae una sola intención |
| Tool use | El modelo puede responder solo, sin datos externos | La respuesta debe salir del clasificador real: el modelo de lenguaje no sabe qué canciones tiene el catálogo |
| ReAct | La tarea es de un solo paso fijo; el ciclo solo agrega llamadas | El resultado decide el paso siguiente: con confianza baja hay que pedir más letra |

**¿Por qué no un solo agente con todas las herramientas?** Con tres herramientas también
funcionaría, y es lo primero que conviene probar. El router gana porque: (1) cada especialista
tiene reglas propias que en un solo prompt se pisarían; (2) cada uno ve solo sus herramientas y se
equivoca menos; (3) lo que está fuera de alcance se resuelve con una sola llamada; y (4) el router
se puede medir como un clasificador. El precio es una llamada extra por pedido.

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
| Confianza mínima del router | 0,6: por debajo pide una aclaración y no usa herramientas | `agente.umbral_router` en `params.yaml` |
| Mensajes por conversación | 10 | `agente.max_mensajes` |
| Caracteres por mensaje | 1000 | `agente.max_caracteres` |
| Llamadas a herramientas por pedido | 3; al pasarse responde «límite alcanzado» | `agente.max_herramientas` |
| Espera al modelo y a la API | 30 s y 20 s | `agente.timeout_modelo` y `agente.timeout_servicio` |
| Reintentos a Gemini | Hasta 3, solo si responde 500 o 503 | `ModeloGemini` en `modelo.py` |
| Cuota agotada (429) o modelo caído (5xx, tiempo de espera) | Pasa al siguiente modelo de la lista y pausa el que falló (1 h si es cuota, 5 min si está caído); si todos fallan, lo dice al usuario | `agente.modelos_respaldo` y `ModeloGemini` |
| Fallan todos los modelos de Gemini | Sigue con el modelo local `qwen2.5:3b` en Ollama, con 120 s de espera | `agente.modelo_local` |
| Validación del fragmento | La del primer parcial: texto vacío, más de 1000 caracteres o menos de 3 palabras | `POST /api/predict` |

**Validación de entrada:** `error_de_los_mensajes` en `agente.py` rechaza con 422 la
conversación vacía, los roles desconocidos, los mensajes vacíos o demasiado largos, y la que no
termina en un mensaje del usuario.

**Registro:** cada ejecución escribe una línea JSON en `logs/agente.jsonl`
(`backend/app/agente/registro.py`) con:
- id, fecha, entrada y duración;
- la ruta elegida, el motivo y la confianza del router;
- cada decisión y el modelo que la tomó (Gemini o el local);
- las llamadas al modelo y los tokens de entrada y de salida de la ejecución;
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

### 7.1 Modelo local de respaldo (Ollama)

Si fallan los cuatro modelos de Gemini (sin cuota, saturados o sin internet), el agente sigue con un
modelo local servido por **Ollama** (`backend/app/agente/modelo_local.py`). `ModeloOllama`
implementa la misma interfaz `ModeloDeLenguaje`, así que el agente no cambió: `ModeloConRespaldo`
usa Gemini primero y, si falla, el modelo local, incluso a mitad de una conversación (le pasa los
turnos con herramientas que ya ocurrieron). Los modelos pequeños casi no usan las llamadas nativas a
herramientas, pero sí siguen una salida JSON con esquema: el modelo local elige la acción y la
herramienta de una lista cerrada.

Se probaron dos modelos con los mismos 5 casos, solo con el procesador. Registros:
[`docs/evidencias/registros_modelo_local.jsonl`](evidencias/registros_modelo_local.jsonl).

| Caso | qwen2.5:1.5b | qwen2.5:3b (elegido) |
|---|---|---|
| 1. Válido | No usó la herramienta | `identificar_cancion` → «Gasolina», 100 %. 62,7 s |
| 2. Otra ruta | Se colgó hasta el tiempo límite | `buscar_en_catalogo("Maná")` → 7 canciones. 53,3 s |
| 3. Incompleto | Pidió la letra | Pidió un fragmento sin llamar al clasificador. 17,9 s |
| 4. Fuera de alcance | Correcto | Correcto, sin herramientas. 6,6 s |
| 5. Servicio caído | No intentó la herramienta | Intentó la herramienta y dio el mensaje claro. 21,6 s |

Para comprobar el respaldo real se configuró Gemini con un modelo que no existe: el caso 1 lo
resolvió el modelo local solo (router, herramienta y respuesta) en 47,6 s. Se activa con
`modelo_local.activo: true` en `params.yaml` y necesita `ollama serve` corriendo.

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

`backend/tests/test_agente.py`, `test_modelo_gemini.py` y `test_modelo_local.py` suman **59 pruebas**. Usan
un modelo y un servicio simulados, así que no gastan cuota.

**Escenarios del agente:**
- los cinco casos del enunciado;
- la confianza baja que lleva a pedir otra línea;
- el límite de 3 herramientas;
- el modelo caído y la cuota agotada;
- una ruta desconocida;
- el paso de Gemini al modelo local, también a mitad de una conversación;
- la confianza del router con su umbral, el uso de tokens y el evaluador del router.

**Registro, validación y endpoint:**
- el contenido del registro;
- la validación de la conversación;
- los endpoints: 503 sin clave, 422 con una conversación inválida y los pasos en vivo en orden.

**Herramientas y adaptador:**
- las llamadas HTTP de las herramientas;
- el adaptador de Gemini, con respuestas construidas con los tipos reales de `google-genai`,
  incluido el cambio al modelo de respaldo cuando uno agota su cuota o no responde, y la
  pausa del modelo que falló.

Con las del primer parcial y las del modo reto, pasan **349 pruebas**:

```bash
python -m pytest
```

### 8.4 Evaluación del router como clasificador

El router es, en el fondo, un clasificador, así que se mide como tal: 16 mensajes etiquetados
([`backend/app/agente/casos_router.json`](../backend/app/agente/casos_router.json)), 9 de ellos
**difíciles**, se comparan con el destino que elige el router (la ruta, o «aclaración» si la
confianza no llega a 0,6).

```bash
python -m backend.app.agente.evaluar_router            # Gemini
python -m backend.app.agente.evaluar_router --local    # modelo local de Ollama
```

| Modelo | Exactitud | Difíciles | Observación |
|---|---|---|---|
| Gemini (`gemini-3.5-flash-lite`) | 16/16 (100 %) | 9/9 | «hola» y «tengo una duda» con confianza 0,20: pidió aclaración |
| Local (`qwen2.5:3b`) | 14/16 (88 %) | 7/9 | Los 2 fallos fueron aclaraciones, no rutas equivocadas: dudó con la letra completa y la canción en inglés |

Resultados: [`docs/evidencias/evaluacion_router_gemini.json`](evidencias/evaluacion_router_gemini.json)
y [`evaluacion_router_local.json`](evidencias/evaluacion_router_local.json). En la primera corrida
con Gemini, «Ayúdame a encontrar una canción» fue a aclaración; se precisó en las instrucciones que
un pedido de identificar sin letra va al especialista, que pide la letra, y quedó en 16/16.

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

## 11. Referencias

- Anthropic (2024). *Building effective agents*. https://www.anthropic.com/engineering/building-effective-agents
- Gullí, A. (2025). *Agentic Design Patterns*. Springer.
- Jacobson, I., Booch, G. y Rumbaugh, J. (1999). *The Unified Software Development Process*. Addison-Wesley.
- Kawaida, K. (2026). *Patrones de diseño agénticos* (material de la materia). https://github.com/kenjikv/patrones-agenticos
- Ng, A. (2024). *Agentic design patterns*. DeepLearning.AI, The Batch.
- Pedregosa, F. et al. (2011). Scikit-learn: Machine Learning in Python. *Journal of Machine Learning Research*, 12, 2825-2830.
- Schick, T. et al. (2023). *Toolformer: Language Models Can Teach Themselves to Use Tools*. arXiv:2302.04761.
- Yao, S. et al. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models*. arXiv:2210.03629.
- Google (2026). *Gemini API: Function calling*. https://ai.google.dev/gemini-api/docs/function-calling
- Ollama (2026). *Ollama API*. https://github.com/ollama/ollama/blob/main/docs/api.md
