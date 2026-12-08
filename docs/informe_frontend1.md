# Informe técnico — Frontend 1

**Integrante:** Daniel · **Ramas:** `frontend1-daniel` (aplicación), `frontend1-daniel-modelo` (modelo), `frontend1-daniel-informe` (informe), `frontend1-daniel-correcciones` (correcciones) y `frontend1-daniel-canciones-demo` (catálogo de 500 canciones)

| Área | Tarea |
|---|---|
| Datos | Catálogo de 500 canciones: lista de la demostración desde LRCLIB y las más vistas del espejo de Genius |
| NLP | Vectorizador TF-IDF con n-gramas de palabras y de caracteres; ruido simulado |
| Machine learning | Naive Bayes multinomial; ajuste para 500 canciones; análisis de errores; aviso de confianza baja |
| Aplicación | Búsqueda por texto y por voz, resultado, «¿Era esta?», carga por archivo, catálogo con buscador, base de React y diseño para todos los tamaños de pantalla |

> **Con qué datos están medidos los resultados.** Las secciones 1 a 3 se midieron antes de que
> existiera el catálogo real, con las 10 canciones inventadas de `data/ejemplo/letras_ejemplo.csv`:
> 104 fragmentos para entrenar y 26 para probar, con la división del informe de Backend 1
> (sección 6.3). Cada fragmento de prueba vale casi 4 puntos, así que esas cifras solo indican qué
> revisar. Las secciones 4 y 7 ya usan el catálogo real de 500 canciones.

---

## 1. NLP: vectorizador TF-IDF

Código: `src/nlp/vectorizador.py`. Parámetros: `params.yaml`. Pruebas: `tests/test_vectorizador.py`.

### 1.1 Cómo funciona

1. **TF (frecuencia en el fragmento):** cuántas veces aparece cada n-grama.
2. **IDF (rareza en el catálogo):** un n-grama de pocos fragmentos pesa más que uno de casi
   todos. Así «caja azul» señala una canción y «mi amor» casi ninguna.
3. **Vector de largo 1:** cada fragmento se normaliza para que los cortos y los largos sean
   comparables.

### 1.2 Parámetros

| Parámetro | Valor | Qué hace y por qué |
|---|---|---|
| `analyzer` | `word` | Corta en palabras. `char_wb` corta en caracteres dentro de cada palabra. |
| `ngram_range` | `[1, 2]` | Palabras sueltas y pares de palabras. Con `char_wb`, `[3, 5]`. |
| `max_features` | 50000 | Tamaño máximo del vocabulario. Con los datos de ejemplo no influía: el vocabulario llegaba a 193 n-gramas con palabras 1, 527 con palabras 1–2 y 1.874 con caracteres 3–5. Con el catálogo real, palabras 1–2 llega a unos 92.000, y el tope de 20.000 dejaba afuera frases que identifican una canción (sección 7.2). |
| `min_df` | 1 | Frecuencia mínima. Basta un fragmento, porque una frase puede salir una sola vez en una canción y ser justo la que la identifica. |
| `max_df` | 0,5 | Frecuencia máxima. Quita lo que está en más de la mitad de los fragmentos. Con lematización, «la», «los» y «las» se vuelven «el», y esa es la única palabra que quita en los datos de ejemplo. |
| `sublinear_tf` | `true` | Usa 1 + log(tf): repetir una palabra 5 veces no vale 5 veces más. |

Las palabras de una letra («y», «a», «o») no entran al vocabulario de palabras: es el
comportamiento por defecto de `TfidfVectorizer`, y no se cambió.

### 1.3 Qué n-gramas se comparan

| Variante | Ejemplo con «caja azul» | A favor | En contra |
|---|---|---|---|
| Palabras 1 | `caja`, `azul` | Simple, vocabulario pequeño | Pierde el orden de las palabras |
| Palabras 1–2 | además `caja azul` | Conserva el orden | Vocabulario más grande |
| Caracteres 3–5 | ` ca`, `caj`, `aja`, `azu`, `zul`… | Si una letra está mal, solo se pierden algunos pedazos de la palabra | Vocabulario mucho más grande; no distingue tan bien las frases |

El enunciado pide comparar al menos unigramas contra unigramas + bigramas. Los caracteres se
agregaron porque la aplicación recibe texto dictado o escrito de memoria, con errores. Los
experimentos (`src/models/experiments.py`) comparan ahora **12 variantes por modelo**: reducción
(2) × stop words (2) × n-gramas (3).

Acierto top-1 en validación cruzada de 5 particiones, solo sobre entrenamiento. Cada celda es la
mejor de las 4 combinaciones de reducción y stop words:

| Modelo | Palabras 1 | Palabras 1–2 | Caracteres 3–5 |
|---|---|---|---|
| KNN | **70,3 %** | 68,4 % | 68,3 % |
| Naive Bayes | 65,4 % | 66,4 % | 66,5 % |

Las diferencias son de muy pocos fragmentos: no permiten afirmar que una variante sea mejor. La
elección final debe salir de estos mismos experimentos con el catálogo real.

### 1.4 Cómo cambiar los n-gramas

En `params.yaml`, cambia `vectorizador.ngram_range` (con `analyzer: char_wb`, usa `[3, 5]`) y
reentrena:

```bash
python -m src.pipeline --rapido
```

---

## 2. NLP: ruido simulado

Código: `src/data/ruido.py`. Parámetros: sección `ruido` de `params.yaml`. Pruebas: `tests/test_ruido.py`.

En la aplicación nadie escribe la letra exacta. Medir solo con fragmentos limpios daría una idea
demasiado optimista, así que la **prueba con errores** usa los mismos fragmentos de prueba,
estropeados a propósito.

| Error | Qué simula | Cantidad |
|---|---|---|
| `quitar_palabras` | Se recuerda el verso a medias. Nunca baja de 3 palabras, el mínimo de la API. | 20 % de las palabras |
| `borrar_tildes` | Casi nadie las escribe. Conserva la «ñ». | Todas |
| `cambiar_letras` | Faltas de ortografía y errores al dictar: b↔v, c→s, s→z, z→s, g↔j, y↔i. | 20 % de esas letras |

Ejemplos reales:

| Original | Con errores |
|---|---|
| guardé tu risa en una caja azul | juarde tu risa en una azul |
| el tren de medianoche no se detiene | tren de medianoche no ze detiene |
| Las luces del puerto me hablan de ti | Laz del me hablan de ti |

| Decisión | Justificación |
|---|---|
| Letras que suenan parecido, no al azar | Se parece más a los errores reales en español. |
| Semilla fija (`datos.semilla`) | La prueba estropea siempre igual los mismos fragmentos, así dos entrenamientos se pueden comparar. |
| `prueba_con_errores` en `metrics.json` | Tiene las mismas métricas que `prueba_limpia`, para poder compararlas. |

**Limitaciones:** la tabla de letras es simple, por ejemplo cambia la «c» por «s» también donde
suena /k/. Además, el ruido simulado no reemplaza la prueba con micrófono real, que sigue pendiente.

---

## 3. Machine learning: Naive Bayes

Código: `src/models/nb.py`. Pruebas: `tests/test_nb.py`. Reproducir: `python -m src.models.nb`.

### 3.1 Cómo funciona por dentro

1. **Al entrenar**, por cada canción suma los pesos TF-IDF de cada n-grama en sus fragmentos y
   los convierte en probabilidades: qué tan típico es ese n-grama de esa canción.
2. **Para un fragmento nuevo**, cada canción parte de su probabilidad inicial (la proporción de
   fragmentos que tiene) y suma, por cada n-grama del fragmento, su peso TF-IDF por el logaritmo
   de su probabilidad en esa canción. Se usan logaritmos porque multiplicar muchas
   probabilidades chicas da un número casi cero.
3. **Gana la canción con el mayor total.** `predict_proba` convierte los totales en
   probabilidades que suman 1.

**Por qué «ingenuo»:** supone que los n-gramas son independientes entre sí. En una letra no es
cierto, pero alcanza para decidir qué canción es la más probable.

**Por qué multinomial:** está hecho para conteos, y TF-IDF son conteos con peso.

**Por qué es adecuado aquí:** cada canción es una clase con palabras propias. Da una probabilidad
a todas las canciones, así que las 5 candidatas salen directamente. Además, no compara contra
cada fragmento del catálogo al predecir, como KNN, sino que usa una tabla por canción.

### 3.2 Ajuste de `alpha`

`alpha` es el suavizado: se suma a cada n-grama de cada canción, como si lo hubiéramos visto
alguna vez. Sin eso, una sola palabra que nunca salió en una canción dejaría su probabilidad en
cero. Con `alpha` chico el modelo confía más en lo que vio; con `alpha` grande las canciones se
parecen más entre sí.

Validación cruzada de 5 particiones sobre entrenamiento, con lematización y solo muletillas
(`params.yaml`):

| N-gramas | α = 0,01 | α = 0,1 | α = 0,5 | α = 1 |
|---|---|---|---|---|
| Palabras 1 | 65,4 % | 62,6 % | 55,9 % | 47,2 % |
| Palabras 1–2 | **66,4 %** | 65,5 % | 64,5 % | 50,1 % |
| Caracteres 3–5 | 65,4 % | 64,5 % | 59,7 % | 53,0 % |

Con `alpha` grande el acierto baja en todas las variantes. El mejor es 0,01, el más chico de la
grilla, así que con el catálogo real conviene probar también valores menores. Eso se hizo: la
grilla ahora baja hasta 0,0001 y con 500 canciones gana 0,001 (sección 7.2).

Con esa combinación, en prueba: **top-1 69,2 %, top-5 80,8 %, artista 73,1 %**.

### 3.3 Comparación con el resto

Mejor combinación de cada modelo según la validación cruzada. Con errores es el promedio de 20
pasadas con distinta semilla.

| Modelo | Top-1 | Top-5 | Artista | Top-1 con errores | Top-5 con errores |
|---|---|---|---|---|---|
| **KNN** (k = 1, stem, muletillas, palabras 1): el que eligen los experimentos | **69,2 %** | 84,6 % | 73,1 % | **63,1 %** | 86,5 % |
| Naive Bayes (α = 0,01, lema, lista de spaCy, caracteres 3–5) | 53,8 % | 88,5 % | 61,5 % | 50,6 % | 80,4 % |
| Búsqueda literal | 73,1 % | 84,6 % | 76,9 % | 58,1 % | 85,2 % |
| Siempre la misma canción | 15,4 % | 61,5 % | 26,9 % | 15,4 % | 61,5 % |

- **Naive Bayes y la selección:** la variante con mejor validación cruzada (66,5 %) acierta 53,8 %
  en prueba, mientras que con palabras llega a 69,2 %. Con tan pocos datos, la validación cruzada
  no separa bien las variantes.
- **Búsqueda literal:** con texto limpio gana por un fragmento, lo que no permite concluir nada.
  Con errores se invierte. Era la hipótesis pendiente en el informe de Backend 1 (sección 6.4),
  y el catálogo real la confirma (sección 4.4).

---

## 4. Machine learning: análisis de errores

Código: `notebooks/02_errores.ipynb`, `src/models/errores.py`. Pruebas: `tests/test_errores.py`.

El notebook entrena el modelo que eligen los experimentos y usa el catálogo real si existe
`data/processed/fragmentos.csv`. Con datos reales no muestra versos, solo títulos y conteos,
porque las letras no se suben a Git. Esta sección ya está medida con el catálogo de 500
canciones: 2.536 fragmentos de prueba que el modelo no vio.

### 4.1 Dónde falla

- **Modelo final:** Naive Bayes con α = 0,001, stem, solo muletillas y palabras 1–2. Acierta
  51,7 % en top-1 y falla en 1.226 de los 2.536 fragmentos.
- **Las 5 candidatas ayudan poco:** solo en 215 de los errores (18 %) la canción correcta está
  entre ellas.
- **Los errores están repartidos:** 435 de las 500 canciones tienen al menos uno, y la mitad de
  los errores cae en 110 canciones. Las que nunca acierta son sobre todo canciones largas, como las
  sesiones de Bizarrap.
- **Con menos palabras acierta menos:** 32,3 % con 3 palabras contra 42,9 % con 6.

### 4.2 Por qué falla

Causas en 300 errores al azar (un error puede tener varias):

| Causa | Errores |
|---|---|
| Se parece más a un fragmento de la elegida que a cualquiera de la suya | 86,7 % |
| Tiene palabras fuera del vocabulario | 35,0 % |
| La elegida es del mismo artista | 13,7 % |
| No comparte nada con su canción | 3,3 % |
| La elegida es otra versión (remix, en vivo) | 0,7 % |

1. **El verso casi no se parece al resto de su canción.** Es la causa principal. En los 10
   ejemplos del notebook, el parecido con su canción va de 0,04 a 0,18. Al armar los fragmentos
   se quitan los repetidos: cada estribillo cae una sola vez, en entrenamiento o en prueba, y lo que
   se prueba son sobre todo versos que el modelo no vio de ninguna forma.
2. **Las palabras desconocidas pesan menos que con las canciones inventadas:** allí las tenían
   los 8 errores; con el catálogo real, el 35 %.
3. **Los remixes casi no pesan**, porque el armado del catálogo ya los descarta (sección 7.1).

### 4.3 El aviso de confianza baja

La aplicación avisa «No la reconozco con seguridad». Con versos que el modelo no vio:

| Señal | Promedio en aciertos | Promedio en errores | Errores con aviso | Aciertos con aviso |
|---|---|---|---|---|
| Probabilidad con KNN | 1,00 | 1,00 | 0 % | 0 % |
| Probabilidad con Naive Bayes, aviso bajo 30 % | 0,91 | 0,33 | 58 % | 4 % |
| Parecido con el catálogo, aviso bajo 0,4 | 0,64 | 0,29 | 88 % | 16 % |

Con las canciones inventadas, la probabilidad no avisaba en ningún error. Con el catálogo real,
Naive Bayes ya avisa en más de la mitad, y el parecido separa todavía mejor. La API usa el modelo
que aprendió toda la letra y combina las dos señales (sección 7.3).

### 4.4 Con los errores del usuario

| Prueba | Top-1 | Top-5 |
|---|---|---|
| Sin errores | 51,7 % | 60,1 % |
| Palabras de menos | 48,8 % | 57,5 % |
| Sin tildes | 51,1 % | 59,7 % |
| Letras cambiadas | 49,0 % | 58,3 % |
| Todos a la vez | 44,7 % | 54,4 % |

- **TF-IDF aguanta mejor los errores que la búsqueda literal.** Con todos los errores a la vez,
  la búsqueda literal baja de 40,6 % a 30,6 %, y la ventaja del modelo crece de 11 a 14 puntos. Se
  confirma la hipótesis del informe de Backend 1 (sección 6.4).
- **Sin tildes casi no cambia**, porque el stem las quita igual.
- **Los n-gramas de caracteres no ganan con el catálogo real.** Con letras cambiadas, Naive Bayes
  logra 44,7 % con caracteres contra 49,0 % con palabras 1–2, y KNN 42,9 % contra 46,1 %. Con las
  canciones inventadas parecía lo contrario.

### 4.5 Qué conviene hacer

1. **Pedir el estribillo o dos líneas.** Con versos ya aprendidos, el modelo final acierta entre
   95 % y 97 % con una sola línea (sección 7.2).
2. **Mantener el aviso combinado** y volver a ajustar el corte si cambia el catálogo.
3. **Mirar también `prueba_con_errores` al elegir el modelo:** los experimentos eligen solo con
   texto limpio.
4. **Mantener las 5 candidatas y pedir fragmentos largos**, como ya hace la pantalla de resultado.

---

## 5. Aplicación

Código: `frontend/`. React 19, React Router 7 y Vite 8, con versiones fijas en `package.json`.

| Pantalla o pieza | Qué hace |
|---|---|
| `pages/Buscar.jsx`, `components/Microfono.jsx` | Micrófono y campo de texto en una sola vista; lo dictado se escribe solo en el campo |
| `pages/Resultado.jsx` | Canción, artista, probabilidad, otras candidatas, frase que coincide y aviso de confianza baja |
| `components/EraEsta.jsx` | Responder si era la canción, con sesión |
| `components/UltimasBusquedas.jsx` | Las 3 búsquedas más recientes del usuario |
| `pages/Archivo.jsx` | Subir un .csv o .txt, ver los resultados y descargarlos en CSV |
| `components/Catalogo.jsx` | En Métricas, las 500 canciones del catálogo con un buscador que no distingue tildes ni mayúsculas, acepta varias palabras en cualquier orden y ordena por canción o por artista |
| `App.jsx`, `api/cliente.js`, `sesion/`, `tema/` | Rutas, cliente de la API, sesión y tema claro y oscuro |

La base de React le tocaba a Frontend 2, pero hacía falta para empezar.

| Decisión | Justificación |
|---|---|
| Web Speech API en el navegador, con idioma fijo `es-ES` | No necesita servidor de voz. Chrome en Latinoamérica reporta `es-419`, que no todos los servicios de reconocimiento aceptan. |
| Lo dictado se agrega al final del campo, y hay un botón «Borrar» | No se pierde lo escrito. Para repetir una toma, primero se borra. |
| El campo no se edita mientras escucha | Lo que llega del reconocimiento pisaría lo que se escribe. |
| Origen «voz» si se usó el micrófono | La base guarda el origen, y `usuarios_reales` mide el acierto por origen. |
| Las reglas del texto y del archivo las valida solo la API | Evita mantenerlas en dos lugares; la pantalla muestra el mensaje de la API. |
| La búsqueda viaja en `location.state` | El resultado sigue ahí al recargar o volver atrás, sin consultar de nuevo la API. |
| Sin sesión, «¿Era esta?» invita a ingresar y guarda el resultado | Para volver a él después de ingresar. |
| Si la búsqueda no es del usuario actual, se repite antes de responder | La API solo deja responder las búsquedas propias. |
| CSV con marca BOM | Excel lee bien las tildes. |
| Medidas en `rem`; el texto base crece desde 1920 px de ancho | En monitores grandes todo crece junto, y respeta el tamaño de letra del navegador. |
| Menú en su propia fila hasta 900 px; filas de la tabla como tarjetas | Nada obliga a mover la página de lado en tablet y celular. |
| Logo en SVG sin fondo, con la nota en `currentColor` | Se ve nítido en cualquier tamaño y cambia de color con el tema. |

**Cómo se probó:** el frontend no tiene pruebas automatizadas. Se probó en el navegador contra la
API real: búsqueda, errores de la API, resultado, archivo y tema. «¿Era esta?» se probó de punta a
punta con la pantalla de ingreso de Frontend 2: sin sesión lleva a ingresar o crear la cuenta,
vuelve al resultado, y la respuesta se puede cambiar en el historial. La voz se probó con un
reconocedor simulado. También se midió que no haya desbordes en 138 combinaciones de ancho y estado
de pantalla, de 280 a 3840 px.

**Limitaciones:**

- **El micrófono real no está probado.**
- La búsqueda por voz solo funciona en navegadores con Web Speech API, como Chrome y Edge, y con internet.
- «¿Era esta?» no deja elegir la canción correcta, como proponía el reparto, porque la API solo guarda sí o no.

---

## 6. Pruebas automatizadas

```bash
python -m pytest -q
```

| Archivo | Qué cubre |
|---|---|
| `test_vectorizador.py` | Parámetros de `params.yaml`, n-gramas de palabras y caracteres, `max_features`, `max_df`, reentrenar con otros n-gramas |
| `test_ruido.py` | Cada error, mínimo de palabras, «ñ», mayúsculas, misma salida con la misma semilla |
| `test_nb.py` | Pasos del pipeline, suavizado, efecto de `alpha`, grilla, serialización, Naive Bayes dentro de `Predictor`, aviso por parecido |
| `test_errores.py` | Tablas de errores, candidatas iguales a las de la aplicación, explicación de cada error |
| `test_datos.py` (las pruebas de la sección 7) | Lista de la demostración y LRCLIB, descarga por partes del espejo con reintentos y sin archivos a medias, tildes de los artistas, remixes y versiones |

Ninguna prueba descarga nada: todas usan datos inventados.

---

## 7. Catálogo real de 500 canciones

Rama `frontend1-daniel-canciones-demo`, pull request #18.

### 7.1 De dónde salen las canciones

| Origen | Canciones | Cómo |
|---|---|---|
| `canciones_demo` en `params.yaml` | 315 | Las 20 de la demostración y 295 éxitos de baladas, rock, salsa, cumbia, regional y urbano. En el repositorio solo hay título y artista; la letra se baja de LRCLIB a `data/raw/`, que no se sube a Git. |
| Espejo de Genius en HuggingFace | 185 | Las más vistas entre 271.271 canciones en español. |

El catálogo queda con 12.669 fragmentos: 10.133 para entrenar y 2.536 para probar.

| Decisión | Justificación |
|---|---|
| Una lista además del ranking de vistas | El ranking de Genius casi no tiene clásicos: «La Incondicional» tiene 34.000 vistas y el corte de las 500 más vistas queda cerca de 180.000. |
| Leer los parquet del espejo por partes, con `pyarrow` | `/rows` respondía 429 y 503 durante horas. Los archivos sí se descargan, pero pesan 9 GB: primero se leen las columnas cortas de los 32 y después solo las letras elegidas. |
| Fuera los remixes y versiones que repiten más del 20 % de los versos de una canción ya elegida | Dos clases con la misma letra no se pueden separar. Entre las 1000 más vistas salen 45 de 962, y las que repiten entre 20 % y 60 % eran todas remixes o versiones. |
| Recuperar las tildes de los artistas | El espejo borró las letras especiales: ROSALÍA quedaba «ROSALA». Siguen bien en `features` y en marcas como «[Coro: ROSALÍA]»; se corrigieron 124 de 1000. |
| Al menos 6 fragmentos por canción de la lista | Así la validación cruzada mantiene 5 particiones. Por eso quedaron fuera «Llorando Se Fue» y «Eres Mentirosa». |

### 7.2 Ajuste del modelo

Con 500 canciones, la configuración anterior empeoraba la demostración. Primera versión del
catálogo: las 20 de la demostración y las 480 más vistas. Palabras 1–2 con lematización:

| Configuración | Versos no vistos, top-1 | Una línea ya aprendida (las 20) | Media línea (las 20) |
|---|---|---|---|
| Naive Bayes, α = 0,1, 20.000 n-gramas (la anterior) | 32,9 % | 53,9 % | 31,7 % |
| Naive Bayes, α = 0,01, 20.000 n-gramas | 41,9 % | 87,2 % | 60,2 % |
| Naive Bayes, α = 0,001, 20.000 n-gramas | 41,8 % | 94,0 % | 71,7 % |
| Naive Bayes, α = 0,001, 50.000 n-gramas | 42,5 % | 96,6 % | 75,7 % |
| KNN, k = 1, sin tope | 40,1 % | 96,6 % | 82,2 % |

- **Por qué un `alpha` tan chico:** con TF-IDF cada fragmento es un vector de largo 1, así que
  suma poco. Con 500 canciones, un `alpha` de 0,1 tapa lo aprendido.
- **Por qué 50.000 y no sin tope:** Naive Bayes guarda una tabla de canciones por n-gramas. Con
  50.000 el modelo pesa 388 MB; sin tope pesaría casi el doble.

Los experimentos completos eligieron Naive Bayes con stem, muletillas, palabras 1–2 y α = 0,001
(validación cruzada: 48,9 %). Tardan 2 minutos.

Prueba con los 2.536 fragmentos reservados:

| Método | Top-1 | Top-5 | Artista |
|---|---|---|---|
| Modelo | 51,7 % | 60,1 % | 53,9 % |
| Modelo, con errores simulados | 44,8 % | 54,5 % | 46,3 % |
| Búsqueda literal | 40,6 % | 49,7 % | 41,9 % |
| Siempre la misma canción | 1,1 % | 4,5 % | 3,0 % |

Estas cifras se mueven cerca de 2 puntos según cómo se reparten los fragmentos: al cambiar una
sola canción del catálogo, el top-1 pasó de 53,3 % a 51,7 %. Con las canciones inventadas el
modelo acertaba 69 %, pero eran solo 10 y muy distintas entre sí.

El modelo que usa la aplicación aprende toda la letra después de medir. Con versos que ya
aprendió:

| Cómo se busca | Las 20 de la demostración | Las otras 480 |
|---|---|---|
| Fragmento entero | 100 % | 99 % |
| Una línea | 97 % | 95–96 % |
| Media línea | 83 % | 81–82 % |
| Con errores simulados | 98 % | 95–96 % |

Esto mide qué tan lista está la demostración, no cuánto generaliza el modelo. Por la API, con un
fragmento de cada canción, acertó 494 de 500, en unos 114 ms por pedido.

### 7.3 Aviso de confianza baja

Con α = 0,001, Naive Bayes casi siempre queda muy seguro: «el perro come croquetas en la cocina»
salía con 95 % y sin aviso. Ahora el aviso también salta si el coseno con el fragmento más
parecido del catálogo queda bajo `api.umbral_parecido` (0,4). Con el modelo final:

| Texto | Con aviso |
|---|---|
| 4 frases inventadas | 4 |
| Un fragmento de 300 canciones que no están en el catálogo | 244 (81 %) |
| Una línea de 1000 fragmentos del catálogo | 28; de esos, 3 eran aciertos |

Con 0,35 se escapaban 2 de las frases inventadas.

### 7.4 Limitaciones

- **Micrófono:** no se probó con estas canciones.
- **Clonar desde cero tarda:** la primera descarga lleva más de una hora, porque LRCLIB limita
  los pedidos y HuggingFace suma unos 20 minutos. Para la presentación conviene copiar `data/` y
  `models/`.
- **Datos curiosos:** varias canciones de Genius solo están como remix, por ejemplo «Te Boté
  Remix», y entró una batalla de rap.
- **Probabilidad poco informativa:** casi siempre es alta; por eso el aviso mira el parecido.

---

## 8. Uso de asistentes de IA

Se usó Claude (Anthropic), con Claude Code, para proponer y escribir código, pruebas, el notebook y
este informe, y para ejecutar las comprobaciones. Los commits de los pull requests #7 y #9 llevan
la línea `Co-Authored-By: Claude`. Los de #11 (este informe), #14 (correcciones) y #18 (catálogo de
500 canciones) se hicieron con la misma ayuda, aunque no lleven esa línea. Las letras no se
escribieron con IA: se descargaron de LRCLIB y del espejo de Genius.
