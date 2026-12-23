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
| `POST` | `/subjects/{subject_id}/topics/analyze` | Analiza materiales y exámenes procesados para detectar temas importantes. |
| `GET` | `/subjects/{subject_id}/topics` | Lista los temas detectados. |

## Resúmenes antiguos

| Method | Route | Description |
|---|---|---|
| `POST` | `/subjects/{subject_id}/summaries` | Genera un resumen. Body opcional: `{"topic_ids":[1,2]}`. |
| `GET` | `/subjects/{subject_id}/summaries` | Lista los resúmenes de una asignatura. |
| `GET` | `/summaries/{summary_id}` | Devuelve un resumen concreto. |
| `DELETE` | `/summaries/{summary_id}` | Elimina un resumen. |

## Extracción de exámenes

La extracción divide los enunciados en preguntas individuales y conserva el contexto común necesario.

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
| `POST` | `/subjects/{subject_id}/questions/relations/build` | Detecta coincidencias exactas y candidatos locales, y clasifica candidatos dudosos con Gemini. |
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
| `GET` | `/subjects/{subject_id}/questions/occurrences` | Lista una aparición por examen y grupo canónico, incluyendo año conocido o desconocido. |

Cada respuesta incluye:

- `known_frequency`: número de años distintos con aparición confirmada.
- `unknown_frequency`: apariciones cuyo examen no tiene año.
- `year_counts`: cantidad de apariciones por año.
- `recency_weight`: suma de pesos según la antigüedad relativa.
- `final_weight`: peso final actual, igual a `recency_weight` en esta versión.

La recencia usa `RECENCY_WEIGHTS`; el valor predeterminado es `3,2,1,0.5`. Los años conocidos se ordenan de más reciente a más antiguo; los años posteriores reciben los últimos pesos disponibles.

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
| `DELETE` | `/mock-exams/{mock_exam_id}` | Elimina un simulacro. |
