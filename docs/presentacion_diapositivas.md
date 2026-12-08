# Presentación del Proyecto: Musiq
## Identificador de Canciones por Letra en Español

> **Asignatura:** Tópicos y Programación Avanzada  
> **Proyecto Integrador:** Clasificación Multiclase de Texto con Machine Learning y NLP  
> **Equipo:**  
> * **Backend 1:** Luis Fernando Angulo Heredia — Reg. 215001958 (Normalización, Tokenización, KNN, Líneas Base, Auth & BD)  
> * **Backend 2:** Victor Adolfo Lozada Arias — Reg. 221044914 (Stop words, Lematización/Stemming, FastAPI, Pipeline)  
> * **Frontend 1:** Daniel Joaquin Mamani Peña — Reg. 222157933 (React + Vite, Voz/Speech, TF-IDF, Naive Bayes, Análisis de Ruido)  
> * **Frontend 2:** Julio Cesar Quispe Delgado — Reg. 219198322 (Dataset Genius/Kaggle, Catálogo, Métricas, Vistas de Historial y Análisis)  

---

<!-- SLIDE 1 -->
# Diapositiva 1: Portada
### 🎵 Musiq: Identificador de Canciones por Letra en Español

* **Subtítulo:** Sistema inteligente de recuperación y clasificación multiclase de letras musicales mediante NLP y Machine Learning.
* **Integrantes y Roles:**
  * Daniel Joaquin Mamani Peña — Reg. 222157933 (Frontend 1: UI Core, Reconocimiento de Voz, TF-IDF, Naive Bayes)
  * Julio Cesar Quispe Delgado — Reg. 219198322 (Frontend 2: Dataset, Catálogo, Métricas, Visualizador NLP)
  * Luis Fernando Angulo Heredia — Reg. 215001958 (Backend 1: Normalización, Tokenización, KNN, Auth, DB)
  * Victor Adolfo Lozada Arias — Reg. 221044914 (Backend 2: Preprocesamiento, FastAPI, Orquestación)
* **Fecha:** Noviembre 2026

> 🗣️ **Notas del expositor:**  
> "Buenas tardes profesor y compañeros. Hoy presentamos **Musiq**, una plataforma que permite identificar canciones y artistas en español a partir de un fragmento recordado, escrito o cantado por el usuario. Abordamos este desafío como un problema de procesamiento de lenguaje natural y clasificación supervisada multiclase de extremo a extremo."

---

<!-- SLIDE 2 -->
# Diapositiva 2: El Problema y la Solución

### El Desafío
* Recordar el nombre de una canción o artista a partir de una sola estrofa o frase suele ser difícil.
* Los usuarios suelen recordar fragmentos cortos (6 a 12 palabras), con errores ortográficos, palabras alargadas ("*nocheee*") o transcripciones fonéticas imprecisas por voz.

### Nuestra Solución: Musiq
* **Clasificación supervisada multiclase:** Cada canción del catálogo representa una clase única (`Título — Artista`).
* **Pipeline NLP robusto:** Limpieza de ruido, normalización ortográfica y reducción lingüística adaptada al español musical.
* **Modelos integrados:** KNN con distancia coseno y Naive Bayes Multinomial con representación vectorial TF-IDF.
* **Experiencia completa:** Interfaz web en React con entrada por texto y voz, respaldada por una API en FastAPI y persistencia en PostgreSQL.

> 🗣️ **Notas del expositor:**  
> "A diferencia de Shazam, que analiza huellas acústicas de audio grabado, Musiq resuelve la búsqueda cognitiva: cuando una persona canta o escribe de memoria un fragmento imperfecto. La tarea técnica es clasificar textos cortos en un catálogo de cientos de clases con alta precisión."

---

<!-- SLIDE 3 -->
# Diapositiva 3: Arquitectura General del Sistema

```mermaid
flowchart LR
    A["Dataset Genius / Kaggle\n(500 Canciones)"] --> B["Pipeline NLP\n(Limpieza + TF-IDF)"]
    B --> C["Modelos ML\n(KNN / Naive Bayes)"]
    C --> D["model.joblib"]
    D --> E["FastAPI REST API\n(POST /api/predict)"]
    E <--> F["PostgreSQL\n(Docker: Auth + Historial)"]
    E <--> G["Frontend React + Vite\n(Texto y Voz)"]
```

### Componentes Clave:
1. **Entrenamiento sin fuga de datos:** `python -m src.pipeline` entrena y serializa el modelo a `models/model.joblib`.
2. **Backend unificado:** La API reutiliza exactamente el mismo preprocesamiento y transformador TF-IDF del entrenamiento.
3. **Persistencia y auditoría:** Registro de usuarios (JWT) y retroalimentación de aciertos (*«¿Era esta canción?»*).

> 🗣️ **Notas del expositor:**  
> "Un punto fundamental de nuestra arquitectura es la paridad entre entrenamiento y producción: la API nunca reimplementa la normalización ni la vectorización; carga el pipeline congelado para garantizar que cualquier frase se procese con las mismas reglas matemáticas con las que se entrenó."

---

<!-- SLIDE 4 -->
# Diapositiva 4: Datos y Construcción del Catálogo

### Origen y Selección
* **Dataset base:** Carlos GDCJ / Genius Lyrics (filtrado exclusivo a idioma español).
* **Catálogo:** Las **500 canciones más populares / vistas** (500 clases distintas).

### Generación de Fragmentos (Ventana Deslizante)
* Cada letra se divide en fragmentos de **2 líneas** consecutivas.
* **Prevención de fuga de datos (Data Leakage):**
  * Los estribillos y coros repetidos se deduplican dentro de la canción.
  * La división **80% Entrenamiento / 20% Prueba** se realiza de forma estratificada por canción: ningún fragmento del conjunto de test estuvo en el de entrenamiento.
* **Volumen:** Más de 10,000 fragmentos de entrenamiento y evaluación.

> 🗣️ **Notas del expositor:**  
> "Un error clásico en clasificación de letras es mezclar estribillos repetidos entre train y test. Nosotros eliminamos fragmentos idénticos antes de dividir 80/20 por canción, garantizando que el modelo sea evaluado ante versos que nunca antes vio."

---

<!-- SLIDE 5 -->
# Diapositiva 5: Pipeline de NLP (Paso a Paso)

| Paso | Técnica aplicada | Ejemplo de entrada → salida |
|---|---|---|
| **1. Limpieza** | Eliminación de marcas de Genius (`[Coro]`, `[Intro]`) | `"[Coro] Ella me levantó"` → `"Ella me levantó"` |
| **2. Normalización** | Minúsculas, remover URLs, puntuación, emojis y colapso de letras alargadas | `"¡NOCHEEE! 💃 https://..."` → `"noche"` |
| **3. Tokenización** | Expresión regular de palabras en español, con tildes y `ñ` | `"pa' la disco"` → `["pa", "la", "disco"]` |
| **4. Stopwords** | Filtrado de muletillas musicales (`ay`, `eh`, `oh`, `yeah`) | Remueve ruido sin perder palabras clave |
| **5. Reducción** | Lematización con spaCy (`es_core_news_sm`) o Stemming Snowball | `"cantando"` → `"cantar"` |

> 🗣️ **Notas del expositor:**  
> "El orden de la normalización es estricto: por ejemplo, removemos las URLs antes de quitar la puntuación para evitar que queden fragmentos rotos como 'http www'. Además, el apóstrofo se quita pero la palabra queda: 'pa'' se convierte en 'pa', y 'pa'l' en 'pal'."

---

<!-- SLIDE 6 -->
# Diapositiva 6: Vectorización TF-IDF y Representación de Texto

### ¿Por qué TF-IDF Sublineal?
* **TF-IDF:** Pondera palabras frecuentes en un fragmento pero raras en el resto del catálogo (mayor poder discriminativo).
* **Fórmula sublineal:** \( 1 + \log(\text{tf}) \) para evitar que una palabra repetida 3 veces en dos líneas domine artificialmente el vector.

### Estrategia de N-Gramas:
* **Palabras (Word N-grams [1, 2]):** Captura unigramas y bigramas relevantes (`corazon partio`, `gasolina`).
* **Caracteres (`char_wb` [3, 5]):** Si se escribe *"despasito"*, comparte 12 de 36 trozos con *"despacito"*, aunque como palabra sea un término distinto.
* **Resultado de los experimentos:** ganaron las palabras 1–2; los caracteres se compararon y no quedaron en producción.

> 🗣️ **Notas del expositor:**  
> "Comparamos n-gramas de palabras y de caracteres con validación cruzada. Los caracteres toleran letras cambiadas, pero en nuestros datos ganaron las palabras 1–2."

---

<!-- SLIDE 7 -->
# Diapositiva 7: Modelos de Machine Learning Evaluados

### 1. K-Nearest Neighbors (KNN)
* **Métrica:** Distancia Coseno sobre vectores normalizados L2.
* **Comportamiento:** Encuentra los fragmentos de entrenamiento más cercanos en el espacio de vectores TF-IDF (cuenta términos; no entiende significados).
* **Ventaja:** Su vecino más cercano es una frase real del catálogo.

### 2. Naive Bayes Multinomial
* **Métrica:** Estimación probabilística con suavizado aditivo (\(\alpha\); con \(\alpha = 1\) sería Laplace).
* **Ventaja:** Rápido y adecuado para matrices dispersas de conteos.

### 3. Líneas Base de Comparación
* **Siempre la misma canción:** 0,7 % top-1.
* **Búsqueda literal:** palabras exactas en común, 36,6 % top-1.
* **Modelo final:** 40,0 % top-1, 50,6 % top-5 y 41,4 % de artista (cifras del informe de Frontend 2, 500 canciones).

> 🗣️ **Notas del expositor:**  
> "El modelo que queda se elige por validación cruzada, no por preferencia. Supera a las dos líneas base, aunque la búsqueda literal queda cerca. La frase más parecida que muestra la app se calcula aparte, con similitud coseno, sea cual sea el modelo ganador."

---

<!-- SLIDE 8 -->
# Diapositiva 8: Evaluación y Métricas de Rendimiento

### Protocolo de Pruebas:
1. **Prueba Limpia (Test Split):** Fragmentos reales sin alteraciones.
2. **Prueba con Ruido Simulado:**
   * Pérdida de palabras (20% eliminadas al azar).
   * Supresión de tildes.
   * Modificación de letras similares fonéticamente (simulando errores de transcripción o voz).
3. **Prueba con Usuarios Reales:** Métrica calculada en producción a través del botón *«¿Era esta canción?»*.

### Métricas de Evaluación:
* **Top-1 Accuracy:** La predicción número 1 es exactamente la canción buscada.
* **Top-5 Accuracy:** La canción correcta está entre las 5 candidatas sugeridas.
* **Acierto de Artista:** La canción sugerida pertenece al artista correcto (muy valioso en géneros como baladas o cumbia donde el estilo es consistente).

> 🗣️ **Notas del expositor:**  
> "No nos quedamos con el acierto en datos limpios. Simulamos ruido fonético y de tipeo para evaluar la degradación del modelo, y en producción recolectamos la validación del usuario real."

---

<!-- SLIDE 9 -->
# Diapositiva 9: Backend, API y Persistencia

### Stack Tecnológico:
* **FastAPI:** Documentación interactiva Swagger OpenAPI (`/api/docs`), CORS y validación con Pydantic.
* **PostgreSQL + Docker:** Base de datos relacional para usuarios, sesiones y registro de consultas.
* **Seguridad:** Hashing de contraseñas con `bcrypt` y tokens `JWT` de 8 horas de vigencia.

### Endpoints Principales:
* `POST /api/predict`: Recibe el fragmento, ejecuta el pipeline y devuelve:
  * Top-1 y Top-5 candidatas con puntajes de confianza.
  * Frase de la letra original con mayor coincidencia.
* `POST /api/auth/login` y `/registro`: Autenticación de usuarios.
* `GET /api/historial` y `PUT /api/historial/{id}/respuesta`: Gestión de búsquedas y feedback.

> 🗣️ **Notas del expositor:**  
> "El backend está encapsulado con Docker Compose para que cualquier desarrollador o evaluador pueda levantarlo con un solo comando. La API responde en menos de 50 milisegundos por inferencia."

---

<!-- SLIDE 10 -->
# Diapositiva 10: Frontend e Interfaz de Usuario

### Características Principales:
* **Desarrollo en React + Vite:** Interfaz responsiva moderna con modo claro y oscuro.
* **Entrada Dual:**
  * Caja de texto con autocompletado y análisis en tiempo real.
  * Reconocimiento de voz en el navegador mediante **Web Speech API**.
* **Visualizador Interactivo de NLP (`/analizar`):** Muestra al usuario cómo se transforma su frase paso a paso (minúsculas, lemas, tokens).
* **Feedback Activo:** Botones *«¿Era esta?»* para registrar aciertos y reentrenar a futuro.

> 🗣️ **Notas del expositor:**  
> "Diseñamos la interfaz no solo como un buscador, sino como una herramienta explicable: la pantalla de análisis desglosa cómo el pipeline de NLP limpió el texto antes de entregárselo al clasificador."

---

<!-- SLIDE 11 -->
# Diapositiva 11: Demostración en Vivo y Casos de Prueba

### Casos del Catálogo (Reggaetón, Baladas, Cumbia y Otros):

| Fragmento Ingresado | Canción Esperada | Artista | Desafío para el Modelo |
|---|---|---|---|
| *"a ella le gusta la gasolina dame mas"* | Gasolina | Daddy Yankee | Repetición de términos y jerga |
| *"hawaí de vacaciones mis felicitaciones"* | Hawái | Maluma | Tilde en 'Hawái' y modismos |
| *"dejaria todo porque te quedaras mi credo"* | Dejaría Todo | Chayanne | Frase metafórica y palabras comunes |
| *"una cerveza voy a tomar para olvidar"* | Una Cerveza | Ráfaga | Stop words y vocabulario coloquial |
| *"de aquel amor de musica ligera nada nos libra"* | De Música Ligera | Soda Stereo | Lenguaje poético del rock |

> 🗣️ **Notas del expositor:**  
> "Procederemos a probar estos fragmentos en vivo, tanto escribiéndolos como dictándolos por micrófono para comprobar la velocidad de respuesta y la precisión del Top-1 y Top-5."

---

<!-- SLIDE 12 -->
# Diapositiva 12: Conclusiones y Trabajo Futuro

### Logros del Proyecto:
* Pipeline completo y reproducible: desde la ingesta de datos en crudo hasta una aplicación web productiva.
* Clasificación robusta de texto corto en español ante ruido fonético y ortográfico.
* Arquitectura desacoplada, testeada con `pytest` y contenerizada con Docker.

### Trabajo Futuro:
* Ampliar el catálogo a más de 2,000 canciones utilizando embeddings contextuales (ej. MiniLM o BETO).
* Ajuste fino de hiperparámetros en línea a partir del feedback de los usuarios en PostgreSQL.
* Integración directa con reproductores de música (Spotify / YouTube Music API).

---

<!-- SLIDE 13 -->
# Diapositiva 13: Preguntas y Respuestas
### ¡Muchas gracias por su atención!

* **Repositorio del Proyecto:** GitHub - Identificador de Canciones por Letra
* **Espacio para preguntas del tribunal y docentes.**

