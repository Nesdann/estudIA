(() => {
  const translations = {
    'Español': 'Spanish',
    'Idioma': 'Language',
    'clave': 'key',
    'modelo': 'model',
    'modelos': 'models',
    'predeterminado': 'default',
    'Ej. gemini-…': 'e.g. gemini-…',
    'La app limita todas las llamadas —incluidos reintentos, modelos alternativos y validación de clave— a 4 por minuto y 19 por día UTC. Al alcanzar el límite diario, espera al reinicio UTC.': 'The app limits all calls—including retries, fallback models, and API-key validation—to 4 per minute and 19 per UTC day. When the daily limit is reached, requests resume at the next UTC reset.',
    'Recencia': 'Recency',
    'Cobertura': 'Coverage',
    'Ingresá el identificador de modelo habilitado para tu clave. El alternativo se usa si el principal falla por un error temporal.': 'Enter the model ID enabled for your key. The fallback is used if the primary model encounters a temporary error.',
    'Frecuencia mide en cuántos exámenes aparece la misma pregunta o grupo confirmado como equivalente. Recencia usa pesos 1.00 (este año o el anterior), 0.85 (hace 2), 0.70 (hace 3), 0.60 (hace 4) y 0.50 (hace 5 o más). El peso restante es cobertura de años.': 'Frequency measures how many exams contain the same question or a confirmed equivalent group. Recency uses weights of 1.00 (this year or last year), 0.85 (2 years ago), 0.70 (3 years ago), 0.60 (4 years ago), and 0.50 (5 or more years ago). The remaining weight is year coverage.',
    'Editá un porcentaje y los otros dos se redistribuyen proporcionalmente para mantener el total en 100%. Los cambios se aplican al próximo cálculo del ranking.': 'Edit one percentage and the other two will be redistributed proportionally to keep the total at 100%. Changes apply the next time rankings are calculated.',
    'Cambiar idioma': 'Change language',
    'estudIA — Preparación inteligente': 'estudIA — Smart study preparation',
    'Activar modo claro': 'Switch to light mode',
    'Activar modo oscuro': 'Switch to dark mode',
    'Desactivar modo oscuro': 'Switch to light mode',
    'Del material': 'From study materials',
    'al': 'to',
    'dominio.': 'mastery.',
    'UN LUGAR PARA ENTENDER, NO SOLO REPASAR': 'A PLACE TO UNDERSTAND, NOT JUST MEMORIZE',
    'Tus apuntes se convierten en temas claros, resúmenes para estudiar y prácticas basadas en tus fuentes.': 'Turn your notes into clear topics, study summaries, and practice based on your sources.',
    'Empezar con mi material': 'Start with my materials',
    'Tu espacio de estudio, organizado por materia.': 'Your study space, organized by subject.',
    'RECORRIDO DE ESTUDIO': 'YOUR STUDY JOURNEY',
    'Apuntes y exámenes, juntos o por separado': 'Notes and exams, together or separately',
    'Temas que importan': 'Topics that matter',
    'Según tus fuentes y lo que indicó el docente': 'Based on your sources and instructor guidance',
    'PRIORIDAD': 'PRIORITY',
    'Resumen con sentido': 'A coherent summary',
    'Ordenado para seguir una idea, no una lista': 'Organized around ideas, not just a list',
    'Práctica activa': 'Active practice',
    'Preguntas apoyadas en el material procesado': 'Questions grounded in your processed materials',
    'La prioridad orienta el estudio; no predice qué tomará el profesor.': 'Priorities guide your studying; they do not predict what the instructor will test.',
    'Una materia a la vez.': 'One subject at a time.',
    'Con evidencia visible y progreso propio.': 'With visible evidence and progress you can track.',
    'Materias · Biblioteca · Temas · Banco · Resumen · Respuestas · Frecuencia · Simulacro · Ajustes': 'Subjects · Library · Topics · Content bank · Summary · Answers · Frequency · Practice exam · Settings',
    'Entrar a estudiar': 'Start studying',
    'Cambiar tema de color': 'Change color theme',
    'Asignatura': 'Subject',
    'Opciones de asignatura': 'Subject options',
    'Nueva asignatura': 'New subject',
    'Renombrar asignatura': 'Rename subject',
    'Eliminar asignatura': 'Delete subject',
    'Navegación principal': 'Main navigation',
    'Panel': 'Dashboard',
    'Biblioteca': 'Library',
    'Temas': 'Topics',
    'Banco': 'Content bank',
    'Resumen': 'Summary',
    'Respuestas': 'Answers',
    'Frecuencia': 'Frequency',
    'Frecuencia y recencia': 'Frequency and recency',
    'Simulacro': 'Practice exam',
    'Ajustes': 'Settings',
    'Abrir menú': 'Open menu',
    'Preparado': 'Ready',
    'Subir archivos': 'Upload files',
    'Ingresá el nombre de la asignatura.': 'Enter the subject name.',
    'Ej. Biología celular': 'e.g. Cell biology',
    'Cancelar': 'Cancel',
    'Guardar': 'Save',
    'Eliminar definitivamente': 'Delete permanently',
    'Esta acción no se puede deshacer.': 'This action cannot be undone.',
    'Eliminar': 'Delete',
    'Contenido extraído': 'Extracted content',
    'Cerrar': 'Close',
    'Configuración de servicios': 'Service settings',
    'No hay asignaturas': 'No subjects yet',
    'Creá una asignatura para comenzar a organizar tu estudio': 'Create a subject to start organizing your studies',
    'Resumen más reciente': 'Most recent summary',
    'Temas principales': 'Top topics',
    'Todavía no hay resumen': 'No summary yet',
    'Subí material y generá tu primer resumen': 'Upload materials and generate your first summary',
    'Ir a Resumen': 'Go to Summary',
    'Todavía no hay temas.': 'No topics yet.',
    'Material': 'Materials',
    'Exámenes': 'Exams',
    'estado del estudio': 'study progress',
    'Material de estudio y exámenes antiguos': 'Study materials and past exams',
    'Material de estudio': 'Study materials',
    'Arrastrá tus PDF, JPG/JPEG, PNG o MD aquí': 'Drag your PDF, JPG/JPEG, PNG, or MD files here',
    'Elegir archivos': 'Choose files',
    'Seleccionar todo': 'Select all',
    'Eliminar selección': 'Delete selected',
    'Archivos rechazados': 'Rejected files',
    'No hay archivos aquí': 'No files here',
    'Subí exámenes anteriores para comparar patrones': 'Upload past exams to compare patterns',
    'Subí tus apuntes o material de estudio': 'Upload your notes or study materials',
    'Pendiente · revisar': 'Pending · review',
    'Priorización basada en material, exámenes e indicaciones tuyas': 'Prioritization based on your materials, exams, and guidance',
    'Analizar temas': 'Analyze topics',
    '¿Qué temas remarcó el profesor?': 'Which topics did the instructor emphasize?',
    'Guardar indicación': 'Save guidance',
    'Exámenes distintos': 'Distinct exams',
    'Ver evidencia': 'View evidence',
    'Falta una asignatura': 'No subject selected',
    'Sin evidencia verificada': 'No verified evidence',
    'Cómo leer esta priorización': 'How to read these priorities',
    'Lectura priorizada': 'Prioritized reading',
    'Copiar': 'Copy',
    'Exportar': 'Export',
    'Generar nuevo': 'Generate new',
    'Generá un resumen basado en el material cargado y los temas priorizados.': 'Generate a summary from your uploaded materials and prioritized topics.',
    'Preguntas relacionadas en exámenes anteriores': 'Related questions from past exams',
    'No hay preguntas asociadas con citas verificadas para este tema.': 'There are no questions linked to verified excerpts for this topic.',
    'Cita que vincula este tema': 'Excerpt linking this topic',
    'Repeticiones entre exámenes': 'Questions repeated across exams',
    'Todavía no se detectaron equivalencias.': 'No equivalences detected yet.',
    'Las preguntas repetidas figuran como filas separadas hasta analizarlas.': 'Repeated questions appear as separate rows until they are analyzed.',
    'Buscar preguntas repetidas': 'Find repeated questions',
    'Restaurar pesos 75/15/10': 'Restore 75/15/10 weights',
    'Pesos activos': 'Active weights',
    'Coincidencias para revisar': 'Matches to review',
    'Confirmar equivalencia': 'Confirm equivalence',
    'Marcar distintas': 'Mark as different',
    'Composición del puntaje (0–100)': 'Score breakdown (0–100)',
    'Por qué se agrupó': 'Why these were grouped',
    'Sin evidencia de ocurrencias.': 'No occurrence evidence.',
    'Temas y evidencia agregan contexto, pero no cambian el puntaje': 'Topics and evidence add context but do not change the score',
    'Todavía no hay ranking': 'No ranking yet',
    'Preparación basada en tus exámenes anteriores': 'Practice based on your past exams',
    'Cantidad de preguntas': 'Number of questions',
    'Tipos de pregunta': 'Question types',
    'Respuesta corta': 'Short answer',
    'Desarrollo': 'Essay',
    'Múltiple opción': 'Multiple choice',
    'Exigencia': 'Difficulty',
    'Leve': 'Easy',
    'Estándar': 'Standard',
    'Estricto': 'Strict',
    'Comenzar simulacro': 'Start practice exam',
    'Configurá tu práctica': 'Set up your practice',
    'Después respondé una pregunta por pantalla.': 'Then answer one question per screen.',
    'Escribí tu respuesta…': 'Write your answer…',
    'Finalizar y ver respuestas': 'Finish and view answers',
    'Guardando tu intento…': 'Saving your attempt…',
    'No se pudo enviar el intento': 'Could not submit your attempt',
    'Reintentar': 'Try again',
    'Clave de Gemini': 'Gemini API key',
    'Consultando estado…': 'Checking status…',
    'Nueva clave API': 'New API key',
    'Pegá tu clave aquí': 'Paste your key here',
    'Modelo de IA': 'AI model',
    'Modelo principal': 'Primary model',
    'Modelo alternativo (opcional)': 'Fallback model (optional)',
    'Vacío para desactivar': 'Leave blank to disable',
    'Pesos del ranking': 'Ranking weights',
    'La suma debe ser 100%.': 'The total must equal 100%.',
    'Guardar pesos': 'Save weights',
    'Volver al predeterminado': 'Restore defaults',
    'Restaurar 75 / 15 / 10': 'Restore 75 / 15 / 10',
    'Guardar clave': 'Save key',
    'Eliminar clave': 'Delete key',
    'Guardar modelo': 'Save model',
    'Pesos activos · origen: predeterminado': 'Active weights · source: default',
    'En uso:': 'Active:',
    'origen:': 'source:',
    'origen: predeterminado': 'source: default',
    'Suma actual:': 'Current total:',
    'Uso y límites de Gemini': 'Gemini usage and limits',
    'Consultando uso…': 'Checking usage…',
    'Fragmentos consultables de tus apuntes': 'Searchable excerpts from your notes',
    'Construir banco': 'Build content bank',
    'Reconstruir banco': 'Rebuild content bank',
    'Todavía no construido': 'Not built yet',
    'Construcción en curso': 'Build in progress',
    'Desactualizado · hay material nuevo': 'Out of date · new materials available',
    'Listo para buscar': 'Ready to search',
    'El banco separa tus apuntes en temas y fragmentos': 'The content bank organizes your notes into topics and excerpts',
    'Buscar conceptos en tus apuntes…': 'Search concepts in your notes…',
    'Sin coincidencias': 'No matches',
    'Probá con otras palabras o un concepto más breve.': 'Try different words or a shorter concept.',
    'Abrir fragmento completo': 'Open full excerpt',
    'Organizado desde títulos': 'Organized from headings',
    'Respuestas apoyadas en tus apuntes': 'Answers supported by your notes',
    'Verificada': 'Verified',
    'Respaldada': 'Supported',
    'Faltan fuentes': 'Sources missing',
    'Confianza': 'Confidence',
    'Corregir respuesta': 'Edit answer',
    'Cargando preguntas y fuentes…': 'Loading questions and sources…',
    'Generar respuestas faltantes': 'Generate missing answers',
    'Responder todas': 'Answer all',
    'No se pudo completar la acción': 'Could not complete the action',
    'Intentá de nuevo.': 'Try again.',
    'Procesando…': 'Processing…',
    'Analizando…': 'Analyzing…',
    'Generando…': 'Generating…',
    'Guardando…': 'Saving…',
    'Actualizando…': 'Updating…',
    'Listo': 'Done',
    'Error': 'Error',
    'Material listo': 'Materials ready',
    'Preguntas': 'Questions',
    'Tema': 'Topic',
    'Pregunta': 'Question',
    'Respuesta': 'Answer',
    'Años': 'Years',
    'Importancia': 'Importance',
    'Prioridad': 'Priority',
    'Frecuencia': 'Frequency',
    'Guardar cambios': 'Save changes',
    'Ver resumen': 'View summary',
    'Crear asignatura': 'Create subject',
    'Ir a Resumen': 'Go to Summary',
    'Volver': 'Back',
    'Anterior': 'Previous',
    'Siguiente': 'Next',
    'Sin archivos': 'No files',
    'Subiendo': 'Uploading',
    'Subido': 'Uploaded',
    'Contenido listo': 'Content ready',
    'Clave guardada correctamente': 'API key saved successfully',
    'Clave eliminada': 'API key removed',
    'No se pudo consultar el estado de la clave.': 'Could not check the API key status.',
    'No se pudo guardar la clave. Verificá que sea válida.': 'Could not save the key. Check that it is valid.',
    'No se pudo eliminar la clave.': 'Could not remove the key.',
    'No se pudo consultar el modelo activo.': 'Could not load the active model.',
    'No se pudo guardar el modelo.': 'Could not save the model.',
    'No se pudieron consultar los pesos del ranking.': 'Could not load ranking weights.',
    'Configurada': 'Configured',
    'No hay clave configurada': 'No API key configured',
    'Subí material': 'Upload materials',
    'Generá': 'Generate',
    'Se usa como una pista para priorizar': 'This is used as a prioritization clue',
    'coincidencias pendientes para revisar': 'matches pending review',
    'equivalencias confirmadas; el ranking agrupa sus apariciones.': 'confirmed equivalences; the ranking groups their occurrences.',
    'No hay preguntas asociadas con citas verificadas para este tema.': 'There are no questions linked to verified excerpts for this topic.',
    'Sin resultados': 'No results',
    'Guardar indicación': 'Save guidance',
    'Generar respuestas faltantes / Responder todas': 'Generate missing answers / Answer all',
    'Preguntas relacionadas en exámenes anteriores': 'Related questions from past exams',
    'Cita que vincula este tema': 'Excerpt linking this topic',
    'Fewer than 3 old exams:': 'Fewer than 3 past exams:',
    'No old exams:': 'No past exams:',
    'No study material:': 'No study materials:',
    'No hay material de estudio': 'No study materials',
    'No hay exámenes anteriores': 'No past exams',
    'La pregunta no tiene una respuesta respaldada por el material cargado.': 'This question does not have an answer supported by the uploaded materials.',
    'Respuesta guardada correctamente': 'Answer saved successfully',
    'Tema guardado correctamente': 'Topic saved successfully',
    'Se guardó la indicación del profesor.': 'Instructor guidance saved.',
    'No se pudo guardar la indicación.': 'Could not save the guidance.',
    'No se puede deshacer': 'This cannot be undone',
    'Esta indicación se usa como una pista para priorizar temas, no como evidencia de que aparecerán en el examen.': 'This guidance helps prioritize topics; it is not evidence that they will appear on the exam.',
    'Resumen basado en tus materiales y temas priorizados': 'Summary based on your materials and prioritized topics',
    'No hay resúmenes para esta asignatura.': 'There are no summaries for this subject yet.',
    'Todavía no hay temas analizados': 'No topics have been analyzed yet',
    'Analizá los temas para ver su prioridad y evidencia.': 'Analyze topics to see their priority and evidence.',
    'Sin exámenes anteriores': 'No past exams',
    'Sin preguntas': 'No questions',
    'Sin temas': 'No topics',
    'Importancia estimada': 'Estimated importance',
    'Evidencia de exámenes': 'Exam evidence',
    'Evidencia del material': 'Study-material evidence',
    'Prioridad del profesor': 'Instructor emphasis',
    'Frecuencia y recencia de preguntas': 'Question frequency and recency',
    'Recalcular frecuencia': 'Recalculate frequency',
    'Todavía no hay preguntas repetidas': 'No repeated questions yet',
    'No hay exámenes procesados': 'No processed exams',
    'La frecuencia requiere exámenes anteriores procesados.': 'Frequency analysis requires processed past exams.',
    'Generar simulacro': 'Generate practice exam',
    'Corregir respuestas': 'Grade answers',
    'Ver fuentes': 'View sources',
    'Respuesta esperada': 'Expected answer',
    'Tu respuesta': 'Your answer',
    'Enviar respuesta': 'Submit answer',
    'Sin respuesta': 'No answer',
    'Respuesta modelo': 'Model answer',
    'Evidencia': 'Evidence',
    'Fuente': 'Source',
    'Archivo': 'File',
    'Estado': 'Status',
    'Procesado': 'Processed',
    'Fallido': 'Failed',
    'Pendiente': 'Pending',
    'Ver contenido': 'View content',
    'Descargar': 'Download',
    'Confirmar': 'Confirm',
    'Rechazar': 'Reject',
    'Guardar configuración': 'Save settings',
    'Modelo actualizado': 'Model updated',
    'Pesos guardados': 'Weights saved',
    'No se pudo cargar la información.': 'Could not load the information.',
    'No se pudo guardar.': 'Could not save.',
    'No se pudo eliminar.': 'Could not delete.',
    'Actualizado correctamente': 'Updated successfully',
    'Generado correctamente': 'Generated successfully',
    'Citas verificadas': 'Verified citations',
    'Indicaciones del profesor': 'Instructor guidance',
    'Sin indicación': 'No guidance added',
    'Años analizados': 'Years analyzed',
    'Coincidencias': 'Matches',
    'Relaciones entre preguntas': 'Question relationships',
    'Clasificar conceptos': 'Classify concepts',
    'Clasificar preguntas': 'Classify questions',
    'Buscar en el banco': 'Search the content bank',
    'Buscar': 'Search',
    'Resultado': 'Result',
    'Resultados': 'Results',
    'El archivo se está procesando': 'The file is being processed',
    'Archivo procesado': 'File processed',
    'Procesamiento fallido': 'Processing failed',
    'Generando resumen…': 'Generating summary…',
    'Analizando temas…': 'Analyzing topics…',
    'No se encontraron fuentes': 'No sources found',
    'Todavía no hay material cargado': 'No materials have been uploaded yet',
    'Agregar archivos': 'Add files',
    'Agregar material': 'Add materials',
    'Prioridad estimada, no predicción': 'Estimated priority, not a prediction',
    'La frecuencia refleja los exámenes cargados': 'Frequency reflects the exams you uploaded',
  };
  const translationEntries = Object.entries(translations).sort((a, b) => b[0].length - a[0].length);

  const dynamicTranslations = [
    [/^EstudIA$/, 'EstudIA'],
    [/^(.+) · estado del estudio$/, '$1 · study progress'],
    [/^Gemini terminó: (\d+) solicitudes · (\d+) reintentos · (\d+) cambios al modelo alternativo\. Uso: (.+)\.$/, 'Gemini finished: $1 requests · $2 retries · $3 fallback switches. Usage: $4.'],
    [/^Gemini en curso · (\d+) solicitudes · (\d+) reintentos · (\d+) cambios al modelo alternativo\. Uso: (.+)\.$/, 'Gemini in progress · $1 requests · $2 retries · $3 fallback switches. Usage: $4.'],
    [/^último minuto (\d+)\/(\d+) · hoy (\d+)\/(\d+) \(UTC\)$/, 'last minute $1/$2 · today $3/$4 (UTC)'],
    [/^Solicitudes en el último minuto: (\d+)\/(\d+)\. Uso de hoy \(UTC\): (\d+)\/(\d+); quedan (\d+)\.(?: Se restablece: (.+)\.)?\s*$/, 'Requests in the last minute: $1/$2. Today’s usage (UTC): $3/$4; $5 remaining.$6'],
    [/^En uso: (.+?) · origen: (.+)$/, 'Active: $1 · source: $2'],
    [/^Pesos activos · origen: (.+)$/, 'Active weights · source: $1'],
    [/^Suma actual: ([\d.]+)% \(debe ser 100%\)\.$/, 'Current total: $1% (must equal 100%).'],
    [/^\s*Se restablece: (.+)\.$/, ' Resets at: $1.'],
    [/^(\d+) archivo(s?) (recibido|recibidos); procesando en segundo plano\.$/, '$1 file$2 received; processing in the background.'],
    [/^Subiendo (\d+) archivo(s?)…$/, 'Uploading $1 file$2…'],
    [/^Procesando (\d+) archivo(s?)…$/, 'Processing $1 file$2…'],
    [/^Pregunta (\d+) de (\d+) · (.+)$/, 'Question $1 of $2 · $3'],
    [/^(.+) · Pregunta (.+)$/, '$1 · Question $2'],
    [/^(.+) · (\d+) preguntas?$/, '$1 · $2 questions'],
    [/^No se pudo cargar las asignaturas\. Intentá de nuevo\.$/, 'Could not load subjects. Try again.'],
    [/^No se pudo generar el simulacro\.(.*)$/, 'Could not generate the practice exam.$1'],
    [/^Se borrarán “(.+)”, su texto, sus exámenes y sus preguntas\. Esta acción no se puede deshacer\.$/, '“$1”, its text, exams, and questions will be deleted. This cannot be undone.'],
    [/^La app alcanzó el máximo de (\d+) solicitudes Gemini de hoy \(UTC\)\. Se habilitarán de nuevo a las (.+) UTC\.$/, 'The app reached today’s limit of $1 Gemini requests (UTC). Requests will be available again at $2 UTC.'],
  ];

  const originalText = new WeakMap();
  const originalAttributes = new WeakMap();
  const languageKey = 'estudia.language';
  let language = 'es';

  try {
    language = localStorage.getItem(languageKey) === 'en' ? 'en' : 'es';
  } catch {
    language = 'es';
  }

  function translate(value) {
    if (language !== 'en' || !value) return value;
    if (Object.prototype.hasOwnProperty.call(translations, value)) return translations[value];
    const trimmed = value.trim();
    if (trimmed && Object.prototype.hasOwnProperty.call(translations, trimmed)) {
      return value.replace(trimmed, translations[trimmed]);
    }
    for (const [pattern, replacement] of dynamicTranslations) {
      if (pattern.test(value)) return value.replace(pattern, replacement);
    }
    let result = value;
    for (const [spanish, english] of translationEntries) {
      if (spanish.length >= 5 && result.includes(spanish)) result = result.replaceAll(spanish, english);
    }
    return result;
  }

  function apply(root = document) {
    if (root.nodeType === Node.TEXT_NODE) {
      if (!originalText.has(root)) originalText.set(root, root.nodeValue);
      const source = originalText.get(root);
      const output = translate(source);
      if (root.nodeValue !== output) root.nodeValue = output;
      return;
    }
    if (root.nodeType !== Node.ELEMENT_NODE && root !== document) return;

    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const textNodes = [];
    while (walker.nextNode()) textNodes.push(walker.currentNode);
    for (const node of textNodes) {
      if (!originalText.has(node)) originalText.set(node, node.nodeValue);
      const output = translate(originalText.get(node));
      if (node.nodeValue !== output) node.nodeValue = output;
    }

    const elements = root === document ? [document.documentElement, ...document.querySelectorAll('*')] : [root, ...root.querySelectorAll('*')];
    for (const element of elements) {
      for (const attribute of ['aria-label', 'placeholder', 'title', 'aria-description']) {
        if (!element.hasAttribute?.(attribute)) continue;
        let saved = originalAttributes.get(element);
        if (!saved) {
          saved = new Map();
          originalAttributes.set(element, saved);
        }
        if (!saved.has(attribute)) saved.set(attribute, element.getAttribute(attribute));
        const output = translate(saved.get(attribute));
        if (element.getAttribute(attribute) !== output) element.setAttribute(attribute, output);
      }
    }
    document.documentElement.lang = language;
    if (language === 'en') document.title = translations['estudIA — Preparación inteligente'];
    else document.title = 'estudIA — Preparación inteligente';
  }

  function setLanguage(next) {
    language = next === 'en' ? 'en' : 'es';
    try {
      localStorage.setItem(languageKey, language);
    } catch {
      // Language remains active for the current page if storage is unavailable.
    }
    for (const picker of document.querySelectorAll('[data-language-picker]')) picker.value = language;
    apply(document);
    window.dispatchEvent(new CustomEvent('estudia:language-changed', { detail: { language } }));
  }

  document.addEventListener('change', event => {
    if (event.target.matches('[data-language-picker]')) setLanguage(event.target.value);
  });

  document.addEventListener('DOMContentLoaded', () => {
    for (const picker of document.querySelectorAll('[data-language-picker]')) picker.value = language;
    apply(document);
    const observer = new MutationObserver(records => {
      for (const record of records) {
        if (record.type === 'characterData') apply(record.target);
        else if (record.type === 'attributes') apply(record.target);
        else for (const node of record.addedNodes) apply(node);
      }
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ['aria-label', 'placeholder', 'title', 'aria-description'],
    });
  });

  window.estudiaI18n = { get language() { return language; }, t: translate, apply, setLanguage };
})();
