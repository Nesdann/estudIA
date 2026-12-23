const subjectSelect = document.querySelector('#subject');
const output = document.querySelector('#output');

async function api(path, options) {
  const response = await fetch(path, options);
  const text = await response.text();
  let data;
  try { data = JSON.parse(text); } catch { data = text; }
  if (!response.ok) {
    throw new Error(typeof data === 'string' ? data : (data.detail || 'Error'));
  }
  return data;
}

function escapeHtml(value) {
  return String(value || '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;');
}

function showTitle(title, body) {
  output.innerHTML = `<h2>${escapeHtml(title)}</h2>${body}`;
}

async function loadRanking() {
  const box = document.querySelector('#ranking');
  if (!subjectSelect.value) {
    box.innerHTML = '<p class="empty-text">Selecciona una asignatura.</p>';
    return;
  }

  try {
    await api(`/subjects/${subjectSelect.value}/questions/frequency/calculate`, { method: 'POST' });
    const rows = await api(`/subjects/${subjectSelect.value}/questions/frequency`);
    box.innerHTML = rows.length
      ? rows.slice(0, 8).map((row, index) => `
          <div class="rank" data-rank="${index + 1}">
            <strong>${escapeHtml(row.canonical_question)}</strong>
            <div>${row.known_frequency} años conocidos · peso ${row.final_weight}</div>
          </div>`).join('')
      : '<p class="empty-text">No hay preguntas calculadas.</p>';
  } catch (error) {
    box.innerHTML = `<p class="empty-text">${escapeHtml(error.message)}</p>`;
  }
}

async function loadSubjects(preferredId = null) {
  const subjects = await api('/subjects');
  const previous = subjectSelect.value;
  subjectSelect.innerHTML = subjects
    .map(subject => `<option value="${subject.id}">${escapeHtml(subject.name)}</option>`)
    .join('');

  const preferredStillExists = preferredId && subjects.some(subject => String(subject.id) === String(preferredId));
  const previousStillExists = subjects.some(subject => String(subject.id) === String(previous));
  if (preferredStillExists) {
    subjectSelect.value = String(preferredId);
  } else if (previousStillExists) {
    subjectSelect.value = previous;
  } else if (subjects.length) {
    subjectSelect.value = String(subjects[0].id);
  } else {
    subjectSelect.value = '';
  }

  if (subjects.length) {
    await loadRanking();
    await loadLatestSummary(false);
    await loadFiles();
  } else {
    document.querySelector('#ranking').innerHTML = '<p class="empty-text">No hay asignaturas.</p>';
    document.querySelector('#fileList').innerHTML = '<p class="empty-text">No hay asignaturas.</p>';
    showTitle('Panel de estudio', '<p class="loading">Crea una asignatura para comenzar.</p>');
  }
}

async function loadLatestSummary(showHistory = true) {
  if (!subjectSelect.value) return;

  try {
    const rows = await api(`/subjects/${subjectSelect.value}/summaries`);
    if (!rows.length) {
      showTitle('Resumen', '<p class="loading">Aún no hay resúmenes guardados. Pulsa “Generar nuevo”.</p>');
      return;
    }

    const latest = rows[0];
    const history = showHistory && rows.length > 1
      ? `<div class="history-controls"><h3>Resúmenes guardados</h3>${rows.map(row => `
          <button class="history-summary" data-id="${row.id}" type="button">
            ${escapeHtml(row.created_at.slice(0, 16).replace('T', ' '))}
          </button>`).join('')}</div>`
      : '';

    showTitle('Último resumen', `<pre class="summary-content">${escapeHtml(latest.content)}</pre>${history}`);

    document.querySelectorAll('.history-summary').forEach(button => {
      button.onclick = async () => {
        const saved = await api(`/summaries/${button.dataset.id}`);
        showTitle('Resumen guardado', `<pre class="summary-content">${escapeHtml(saved.content)}</pre>`);
      };
    });
  } catch (error) {
    showTitle('Resumen', `<p class="loading">${escapeHtml(error.message)}</p>`);
  }
}

async function loadLatestMock(showHistory = true) {
  if (!subjectSelect.value) return;

  try {
    const rows = await api(`/subjects/${subjectSelect.value}/mock-exams`);
    if (!rows.length) {
      showTitle('Examen simulacro', '<p class="loading">Aún no hay simulacros guardados. Pulsa “Generar otro”.</p>');
      return;
    }

    const latest = rows[0];
    const history = showHistory && rows.length > 1
      ? `<div class="history-controls"><h3>Simulacros guardados</h3>${rows.map(row => `
          <button class="history-mock" data-id="${row.id}" type="button">
            ${escapeHtml(row.created_at.slice(0, 16).replace('T', ' '))}
          </button>`).join('')}</div>`
      : '';

    renderMock(latest, history);
  } catch (error) {
    showTitle('Examen simulacro', `<p class="loading">${escapeHtml(error.message)}</p>`);
  }
}

function renderMock(mockExam, history = '') {
  const questions = mockExam.questions.map(question => `
    <article class="question">
      <strong>${question.number}. ${escapeHtml(question.question)}</strong>
      <div class="question-meta">${escapeHtml(question.topic || 'General')} · ${escapeHtml(question.type)}</div>
      <details>
        <summary>Ver respuesta</summary>
        <p>${escapeHtml(question.answer)}</p>
        <small>${escapeHtml(question.explanation)}</small>
      </details>
    </article>`).join('');

  const warnings = mockExam.warnings?.length
    ? `<p class="loading">${mockExam.warnings.map(escapeHtml).join('<br>')}</p>`
    : '';

  showTitle(mockExam.title, questions + warnings + history);

  document.querySelectorAll('.history-mock').forEach(button => {
    button.onclick = async () => {
      const saved = await api(`/mock-exams/${button.dataset.id}`);
      renderMock(saved);
    };
  });
}

document.querySelector('#summaryGenerate').onclick = async () => {
  try {
    showTitle('Resumen', '<p class="loading">Generando resumen nuevo…</p>');
    const result = await api(`/subjects/${subjectSelect.value}/summaries/prioritized`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}'
    });
    showTitle('Resumen nuevo', `<pre class="summary-content">${escapeHtml(result.summary.content)}</pre>`);
  } catch (error) {
    showTitle('Resumen', `<p class="loading">${escapeHtml(error.message)}</p>`);
  }
};

document.querySelector('#summaryLatest').onclick = () => loadLatestSummary(true);

document.querySelector('#mockGenerate').onclick = async () => {
  try {
    showTitle('Examen simulacro', '<p class="loading">Generando simulacro nuevo…</p>');
    const result = await api(`/subjects/${subjectSelect.value}/mock-exams`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question_count: Number(document.querySelector('#count').value),
        question_types: ['short_answer', 'development']
      })
    });
    renderMock(result.mock_exam);
  } catch (error) {
    showTitle('Examen simulacro', `<p class="loading">${escapeHtml(error.message)}</p>`);
  }
};

document.querySelector('#mockLatest').onclick = () => loadLatestMock(true);
document.querySelector('#refresh').onclick = loadSubjects;

document.querySelector('#subject').onchange = async () => {
  const deleteButton = document.querySelector('#deleteSubject');
  deleteButton.dataset.confirming = 'false';
  deleteButton.textContent = 'Eliminar';
  deleteButton.classList.remove('delete-confirming');
  await loadRanking();
  await loadLatestSummary(false);
  await loadFiles();
};

document.querySelector('#uploadMaterial').onclick = () => uploadSelectedFiles('material', '#materialFiles');
document.querySelector('#uploadExams').onclick = () => uploadSelectedFiles('exam', '#examFiles');

document.querySelector('#createSubject').onclick = async () => {
  const input = document.querySelector('#newSubjectName');
  const name = input.value.trim();
  if (!name) {
    setSubjectStatus('Escribe el nombre de la asignatura.', 'error');
    return;
  }
  try {
    const created = await api('/subjects', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name })
    });
    input.value = '';
    setSubjectStatus(`Asignatura “${name}” creada.`, 'success');
    await loadSubjects(created.id);
  } catch (error) {
    setSubjectStatus(error.message, 'error');
  }
};

document.querySelector('#deleteSubject').onclick = () => {
  if (!subjectSelect.value) {
    setSubjectStatus('Selecciona una asignatura.', 'error');
    return;
  }

  const name = subjectSelect.options[subjectSelect.selectedIndex].text;
  document.querySelector('#deleteSubjectMessage').textContent =
    `Se eliminará “${name}” y todos sus materiales y exámenes.`;
  document.querySelector('#deleteSubjectDialog').showModal();
};

document.querySelector('#confirmDeleteSubject').onclick = async (event) => {
  event.preventDefault();
  if (!subjectSelect.value) return;

  const name = subjectSelect.options[subjectSelect.selectedIndex].text;
  const subjectId = subjectSelect.value;
  const confirmButton = document.querySelector('#confirmDeleteSubject');
  confirmButton.disabled = true;

  try {
    await api(`/subjects/${subjectId}`, { method: 'DELETE' });
    document.querySelector('#deleteSubjectDialog').close('confirm');
    setSubjectStatus(`Asignatura “${name}” eliminada.`, 'success');
    await loadSubjects();
  } catch (error) {
    setSubjectStatus(error.message, 'error');
  } finally {
    confirmButton.disabled = false;
  }
};

async function loadFiles() {
  if (!subjectSelect.value) {
    document.querySelector('#fileList').innerHTML = '';
    return;
  }

  try {
    const files = await api(`/subjects/${subjectSelect.value}/files`);
    document.querySelector('#fileList').innerHTML = files.length
      ? files.map(file => `
          <div class="file-row">
            <div class="file-info">
              <strong title="${escapeHtml(file.original_name)}">${escapeHtml(file.original_name)}</strong>
              <span>${escapeHtml(file.kind)} · ${escapeHtml(file.status)}</span>
            </div>
            <button class="delete-file" data-id="${file.id}" type="button" title="Eliminar archivo">Eliminar</button>
          </div>`).join('')
      : '<p class="empty-text">No hay archivos cargados.</p>';

    document.querySelectorAll('.delete-file').forEach(button => {
      button.onclick = async () => {
        if (button.dataset.confirming !== 'true') {
          button.dataset.confirming = 'true';
          button.textContent = 'Confirmar';
          button.classList.add('delete-confirming');
          return;
        }
        button.disabled = true;
        try {
          await api(`/files/${button.dataset.id}`, { method: 'DELETE' });
          await loadFiles();
          setUploadStatus('Archivo eliminado.', 'success');
        } catch (error) {
          setUploadStatus(error.message, 'error');
        }
      };
    });
  } catch (error) {
    document.querySelector('#fileList').innerHTML = `<p class="empty-text">${escapeHtml(error.message)}</p>`;
  }
}

function setUploadStatus(message, type = '') {
  const status = document.querySelector('#uploadStatus');
  status.textContent = message;
  status.className = `upload-status${type ? ` upload-status-${type}` : ''}`;
}

async function uploadSelectedFiles(kind, inputId) {
  if (!subjectSelect.value) {
    setUploadStatus('Selecciona una asignatura primero.', 'error');
    return;
  }

  const input = document.querySelector(inputId);
  if (!input.files.length) {
    setUploadStatus('Selecciona al menos un archivo.', 'error');
    return;
  }

  const form = new FormData();
  for (const file of input.files) form.append('files', file);

  setUploadStatus(kind === 'material' ? 'Subiendo material…' : 'Subiendo exámenes…');

  try {
    const result = await api(`/subjects/${subjectSelect.value}/files?kind=${kind}`, {
      method: 'POST',
      body: form
    });
    const accepted = result.accepted.length;
    const rejected = result.rejected.length;
    setUploadStatus(
      `${accepted} archivo(s) aceptado(s)${rejected ? ` · ${rejected} rechazado(s)` : ''}.`,
      rejected ? 'error' : 'success'
    );
    input.value = '';
    await loadFiles();
  } catch (error) {
    setUploadStatus(error.message, 'error');
  }
}

function setSubjectStatus(message, type = '') {
  const status = document.querySelector('#subjectStatus');
  status.textContent = message;
  status.className = `upload-status${type ? ` upload-status-${type}` : ''}`;
}

loadSubjects().catch(error => showTitle('Error', `<p class="loading">${escapeHtml(error.message)}</p>`));
