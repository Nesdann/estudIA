# estudIA — API Contract

Base URL local: `http://127.0.0.1:8000`

## Health

| Method | Route | Description |
|---|---|---|
| `GET` | `/health` | Verifica que la API está disponible. |

## Asignaturas

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects` | Crea una asignatura. Body: `{"name":"Biología"}`. |
| `GET` | `/subjects` | Lista todas las asignaturas. |
| `PATCH` | `/subjects/{subject_id}` | Renombra una asignatura. |
| `DELETE` | `/subjects/{subject_id}` | Elimina la asignatura y sus archivos, temas, resúmenes, exámenes y banco asociado. |

## Configuración de Gemini

| Method | Route | Description |
|---|---|---|
| `GET` | `/settings/api-key` | Indica si hay clave configurada y muestra una versión enmascarada. |
| `PUT` | `/settings/api-key` | Valida y guarda una clave Gemini. Body: `{"api_key":"..."}`. |
| `DELETE` | `/settings/api-key` | Elimina la clave guardada en la base de datos. La variable de entorno sigue teniendo prioridad si está configurada. |
| `GET` | `/settings/gemini-progress` | Devuelve contadores no sensibles de solicitudes, reintentos y cambios de modelo del proceso actual para el indicador de progreso de la UI. |
| `GET` | `/settings/question-score` | Devuelve los porcentajes activos para recencia, frecuencia y cobertura y su origen. |
| `PUT` | `/settings/question-score` | Guarda los pesos del ranking. Body: `{"recency_weight":15,"frequency_weight":75,"coverage_weight":10}`; deben estar entre 0 y 100 y sumar 100. |
| `DELETE` | `/settings/question-score` | Restaura los pesos predeterminados 75/15/10. |

Los pesos del ranking se guardan localmente y se aplican al próximo recálculo. Se pueden modificar desde Ajustes → Pesos del ranking.

## Archivos de asignatura

Los archivos permiten el parámetro de consulta `kind=material` o `kind=exam`.

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/files?kind=material` | Sube uno o varios archivos de estudio. |
| `POST` | `/subjects/{subject_id}/files?kind=exam` | Sube uno o varios parciales o exámenes. |
| `GET` | `/subjects/{subject_id}/files` | Lista los archivos de una asignatura. Puede filtrarse con `kind=material` o `kind=exam`. |
| `GET` | `/files/{file_id}` | Devuelve el detalle de un archivo, estado, error y texto extraído. |
| `POST` | `/files/{file_id}/retry` | Reintenta el procesamiento de un archivo pendiente o fallido. |
| `DELETE` | `/files/{file_id}` | Elimina el archivo físico y su registro. |

Estados posibles de archivo:

- `pending`: pendiente o proceso temporalmente fallido.
- `processed`: texto extraído correctamente.
- `failed`: error permanente o no reintentable.

Formatos admitidos:

- Markdown UTF-8.
- PDF.
- JPG/JPEG.

## Temas antiguos de ranking

Este flujo pertenece al ranking de temas histórico y no sustituye al banco de piezas.

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/topics/analyze` | Detecta temas importantes y calcula su frecuencia contando archivos de examen distintos con citas textuales verificadas. |
| `GET` | `/subjects/{subject_id}/topics` | Lista los temas detectados. |
| `GET` | `/subjects/{subject_id}/teacher-emphasis` | Devuelve la indicación opcional del estudiante sobre temas remarcados por el profesor. |
| `PUT` | `/subjects/{subject_id}/teacher-emphasis` | Guarda o elimina la indicación. Body: `{"text":"El profesor remarcó mitosis"}` (máximo 2000 caracteres; texto vacío para eliminar). |

La indicación del estudiante se usa únicamente como pista adicional al analizar la importancia; no se considera evidencia de examen. La frecuencia temática no es un número estimado por Gemini: el modelo propone la relación tema → examen con una cita textual; el servidor descarta IDs, temas o citas que no existan y cuenta como máximo una vez cada archivo de examen por tema. La respuesta expone `exam_evidence` para revisar los exámenes y citas que forman el conteo.

## Resúmenes antiguos

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/summaries` | Genera un resumen. Body opcional: `{"topic_ids":[1,2]}`. |
| `GET` | `/subjects/{subject_id}/summaries` | Lista los resúmenes de una asignatura. |
| `GET` | `/summaries/{summary_id}` | Devuelve un resumen concreto. |
| `DELETE` | `/summaries/{summary_id}` | Elimina un resumen. |

Las respuestas de resumen incluyen `topic_questions`, agrupadas por tema. Solo se adjuntan preguntas de exámenes cuyo texto o contexto contiene literalmente una cita de evidencia validada para ese tema; si el análisis guardado no tiene evidencia, la lista correspondiente queda vacía.

## Extracción de exámenes

La extracción divide los enunciados en preguntas individuales, separa subapartados con letras cuando puede hacerlo sin ambigüedad y conserva el contexto común necesario.

| Method | Route | Description |
|---|---|---|
| `GET` | `/subjects/{subject_id}/exams` | Lista los exámenes extraídos de una asignatura. |
| `GET` | `/exams/{exam_id}` | Devuelve un examen y sus preguntas. |
| `POST` | `/files/{file_id}/extract-exam` | Extrae manualmente la estructura de un archivo marcado como examen. |
| `POST` | `/exams/{exam_id}/extract` | Reintenta la extracción estructurada de un examen. |
| `PATCH` | `/exams/{exam_id}` | Corrige manualmente el nombre o el año del examen. Body: `{"name":"Primer parcial","year":2025}`. |
| `PATCH` | `/exam-questions/{question_id}` | Corrige el número, texto, contexto o estado de una pregunta. |
| `POST` | `/exams/{exam_id}/confirm` | Confirma las preguntas pendientes del examen y marca el examen como confirmado. |

Estados posibles de pregunta:

- `pending`: extraída y pendiente de revisión.
- `confirmed`: confirmada sin cambios.
- `corrected`: corregida manualmente.

Estados posibles de examen:

- `pending`: necesita revisión o extracción incompleta.
- `confirmed`: metadatos y preguntas revisados.

## Banco de material

El banco divide el material procesado en piezas pequeñas y las organiza por temas y subtemas.

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/bank/build?confirm=false` | Inicia una construcción en segundo plano. Usa `confirm=true` para descartar cambios manuales existentes. |
| `GET` | `/subjects/{subject_id}/bank` | Devuelve el estado de construcción y el árbol tema → subtema. Indica si el banco está obsoleto. |
| `GET` | `/subjects/{subject_id}/bank/unassigned` | Lista las piezas sin subtema, sin incluir su texto completo. |
| `GET` | `/pieces/{piece_id}` | Devuelve una pieza completa con texto, encabezado, archivo y clasificación. |
| `GET` | `/subjects/{subject_id}/bank/search?q=ATP&limit=5&subtopic_id=` | Busca piezas con SQLite FTS5. `q` no puede estar vacío. |

## Edición manual del banco

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/bank/topics` | Crea un tema manual. Body: `{"name":"Energía celular"}`. |
| `PATCH` | `/bank/topics/{topic_id}` | Cambia el nombre, descripción o posición de un tema. |
| `DELETE` | `/bank/topics/{topic_id}` | Elimina el tema y sus subtemas. Las piezas quedan sin asignar. |
| `POST` | `/bank/topics/{topic_id}/subtopics` | Crea un subtema dentro de un tema. |
| `PATCH` | `/bank/subtopics/{subtopic_id}` | Renombra un subtema o lo mueve a otro tema. |
| `POST` | `/bank/subtopics/{subtopic_id}/merge` | Mueve sus piezas al subtema destino y elimina el subtema origen. Body: `{"into_id":12}`. |
| `DELETE` | `/bank/subtopics/{subtopic_id}` | Elimina el subtema. Sus piezas quedan sin asignar. |
| `PATCH` | `/pieces/{piece_id}` | Cambia el subtema de una pieza. Body: `{"subtopic_id":12}` o `{"subtopic_id":null}`. |

Toda modificación manual establece `origin = manual`.

## Banco de respuestas

Asocia una pregunta extraída con una respuesta basada en las piezas del material.

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/answers/build` | Genera respuestas para todas las preguntas existentes de la asignatura. |
| `POST` | `/questions/{question_id}/answer` | Genera o reemplaza la respuesta de una pregunta concreta. |
| `GET` | `/subjects/{subject_id}/answers` | Lista las respuestas y evidencias de una asignatura. |
| `GET` | `/questions/{question_id}/answer` | Devuelve la respuesta asociada a una pregunta. |
| `PATCH` | `/answers/{answer_id}` | Corrige manualmente una respuesta, estado, confianza y conceptos. |

Estados posibles de una respuesta:

- `verified`: una pieza contiene evidencia exacta que respalda la respuesta.
- `supported`: varias piezas permiten una síntesis respaldada.
- `missing`: no se encontró una respuesta clara o no existe evidencia exacta válida.

Confianza posible:

- `high`
- `medium`
- `low`

## Clasificación y agrupación de conceptos

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/concepts/classify` | Sincroniza conceptos de las respuestas, los agrupa exactamente, los clasifica en subtemas locales y usa Gemini solo para pares similares ambiguos. |
| `GET` | `/subjects/{subject_id}/concepts` | Lista los conceptos, su subtema, estado, confianza y concepto canónico. |
| `GET` | `/subjects/{subject_id}/concepts/unclassified` | Lista conceptos sin clasificar o que necesitan revisión. |
| `PATCH` | `/concepts/{concept_id}` | Corrige nombre, descripción, subtema, estado y confianza de un concepto. |
| `POST` | `/concepts/{concept_id}/merge` | Fusiona manualmente un concepto en otro y reasigna sus relaciones. Body: `{"into_id":12}`. |

Estados posibles de clasificación:

- `classified`: asignado a un subtema.
- `needs_review`: existe ambigüedad o requiere revisión humana.
- `unclassified`: no pudo asignarse a un subtema.

## Relaciones entre preguntas

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/questions/relations/build` | Detecta coincidencias normalizadas, filtra candidatos por solapamiento textual y reserva Gemini para pares ambiguos. Los pares aproximados no se unen sin confianza alta. |
| `GET` | `/subjects/{subject_id}/questions/relations` | Lista las relaciones encontradas, ordenadas por puntuación local. |
| `GET` | `/questions/{question_id}/relations` | Lista todas las relaciones donde participa una pregunta. |
| `PATCH` | `/question-relations/{relation_id}` | Confirma, rechaza o corrige manualmente una relación y su pregunta canónica. |

Relaciones posibles:

- `equivalent`: exige esencialmente la misma respuesta y conocimiento.
- `related`: comparte conocimiento pero exige detalles o habilidades distintas.
- `different`: no representa la misma relación de conocimiento.
- `uncertain`: falta evidencia para decidir.

Los métodos posibles son `exact`, `local`, `gemini` y `manual`. La pregunta original nunca se reemplaza ni se elimina.

## Frecuencia y recencia de preguntas

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/questions/frequency/calculate` | Recalcula frecuencias y pesos a partir de relaciones equivalentes confirmadas y años de los exámenes. |
| `GET` | `/subjects/{subject_id}/questions/frequency` | Lista preguntas canónicas ordenadas por peso final y frecuencia conocida. |
| `GET` | `/subjects/{subject_id}/questions/occurrences` | Lista una aparición por examen y grupo canónico, con texto/contexto de origen, explicación del match y asignación fraccionada a temas clasificados. |

Cada respuesta incluye:

- `known_frequency`: cantidad de apariciones confirmadas en exámenes cuyo año se conoce.
- `unknown_frequency`: apariciones cuyo examen no tiene año.
- `year_counts`: cantidad de apariciones por año.
- `recency_weight`: suma de los pesos de decaimiento de las apariciones fechadas.
- `final_weight`: puntaje normalizado entre 0 y 100.
- `score_breakdown`: valores normalizados, pesos, puntos y numeradores/denominadores de recencia, frecuencia y cobertura.
- `topic_weights`: apariciones de la pregunta repartidas entre sus temas clasificados; cada aparición suma una unidad entre todos sus temas.

La página de Frecuencia muestra las fuentes originales de cada aparición y las relaciones pendientes para confirmarlas o descartarlas. Una decisión explícita de que dos preguntas son distintas bloquea su fusión indirecta por una cadena de equivalencias.

En Frecuencia, **Buscar preguntas repetidas** ejecuta el análisis de equivalencias y recalcula el ranking. Las preguntas de texto distinto se agrupan solo si la equivalencia queda confirmada; los casos ambiguos permanecen separados hasta su revisión. La pantalla también indica los pesos activos y permite restaurar 75/15/10.

El puntaje se calcula como `100 × (w_frecuencia × frecuencia + w_recencia × recencia + w_cobertura × cobertura)`. Los pesos predeterminados son 75/15/10, configurables en `/settings/question-score`, y deben sumar 100%. La recencia por aparición usa el año actual como referencia: peso 1.00 para exámenes de este año o del anterior, 0.85 para hace dos años, 0.70 para hace tres, 0.60 para hace cuatro y 0.50 para hace cinco o más. Se cuenta como máximo una aparición por examen. Recencia se normaliza contra la suma de pesos de todos los exámenes fechados; frecuencia es la proporción de todos los exámenes (incluidos los de año desconocido) con la pregunta; cobertura es la proporción de años disponibles en que apareció. Si un denominador es cero, el componente vale cero. Los temas clasificados y la evidencia se muestran como explicación, pero no modifican el puntaje; las preguntas sin clasificar no reciben penalización temática.

## Convenciones de errores

| Código | Significado |
|---|---|
| `200` | Operación completada correctamente. |
| `201` | Recurso creado. |
| `202` | Trabajo iniciado en segundo plano. |
| `204` | Operación completada sin cuerpo de respuesta. |
| `404` | Recurso inexistente o perteneciente a otra asignatura. |
| `409` | Conflict: nombres duplicados, trabajo activo o reconstrucción que descartaría cambios manuales. |
| `422` | Parámetro o cuerpo de petición inválido. |
| `502` | Gemini rechazó o no pudo completar una petición no reintentable. |
| `503` | Gemini temporalmente no disponible, sin cuota o con errores de red reintentables. |

## Límites y reglas generales

- Las respuestas nunca deben basarse en conocimiento fuera del material. Gemini usa solamente piezas candidatas seleccionadas localmente.
- Las citas de evidencia deben aparecer exactamente dentro de una pieza real.
- Los nombres de temas y subtemas no pueden duplicarse dentro del mismo padre.
- Las búsquedas locales están restringidas a la asignatura solicitada.
- Las reconstrucciones son transaccionales: si falla, el banco anterior permanece intacto.
- La API puede tener cambios manuales que deben confirmarse antes de una reconstrucción completa.

## Endpoints Priorizados y Simulacro

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/summaries/prioritized` | Genera un resumen priorizado. Alias compatible del flujo de resumen por temas. |
| `POST` | `/subjects/{subject_id}/mock-exams` | Genera y guarda un examen simulacro basado en material, exámenes y frecuencia. |
| `GET` | `/subjects/{subject_id}/mock-exams` | Lista los simulacros de una asignatura. |
| `GET` | `/mock-exams/{mock_exam_id}` | Devuelve un simulacro concreto. |
| `POST` | `/mock-exams/{mock_exam_id}/attempts` | Envía todas las respuestas del intento y recién entonces devuelve clave esperada y citas verificadas. Body: `{"answers":[{"number":1,"response":"..."}]}`. |
| `POST` | `/mock-exams/{mock_exam_id}/attempts/{attempt_id}/grade` | Corrige cada respuesta con Gemini, considerando respuesta esperada y evidencia; conserva el resultado del intento. |
| `POST` | `/mock-exams/{mock_exam_id}/questions/{question_number}/report` | Marca una respuesta esperada como cuestionada y genera una propuesta alternativa basada en material, con citas textuales validadas. Body opcional: `{"reason":"..."}`. |
| `DELETE` | `/mock-exams/{mock_exam_id}` | Elimina un simulacro. |

La generación y consulta del simulacro no exponen `answer`, `explanation` ni el contenido que contiene la clave. La clave se revela con el envío del intento. Cada respuesta generada se contrasta con fragmentos recuperados del material: solo se muestran como evidencia citas textuales exactas presentes en el archivo. Las claves sin evidencia quedan como `unverified` y la corrección puede marcar la respuesta como no evaluable. Informar una respuesta conserva la original y guarda una propuesta nueva, sin sustituirla automáticamente.
