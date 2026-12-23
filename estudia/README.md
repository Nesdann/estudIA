# estudIA

Study assistant for theoretical exams. Upload your study material and old exams, and (next steps) let Gemini extract the important topics, write summaries and generate mock exams.

**Status:** v0.2 backend. Implementado: UC-01 a UC-10 y UC-12. Incluye resúmenes priorizados, examen simulacro e interfaz web básica.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then edit it if you want
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API (Swagger UI).

## Try it

1. `PUT /settings/api-key` with your Gemini key (validated before saving).
2. `POST /subjects` with `{"name": "Anatomy"}`.
3. `POST /subjects/{id}/files?kind=material` and upload PDF / JPG / MD files (`kind=exam` for old exams).
4. `GET /files/{id}` to see the status (`pending`, `processed`, `failed`) and the extracted text.
5. `POST /subjects/{id}/topics/analyze` to get the ranked important topics (UC-05).
6. `POST /subjects/{id}/summaries` to get a summary by topic (UC-06). Optional body: `{"topic_ids": [1, 2]}`.

## Test it with the real Gemini API

Sample files are in `samples/` (a cell biology note, a PDF, and 3 old exams).

```bash
uvicorn app.main:app --reload          # terminal 1
GEMINI_API_KEY=your_key python scripts/smoke_test.py    # terminal 2
```

It runs all the steps, prints what Gemini returned, and stops with a clear message at the first problem.
Add `--keep` to keep the test subject and inspect it in `/docs`.

## Tests

```bash
pytest
```

## Structure

```
frontend/
  index.html       interfaz gráfica
  styles.css       estilos de la interfaz
  app.js           lógica de navegación y llamadas a la API
app/
  main.py          FastAPI app
  config.py        environment settings
  db.py            SQLAlchemy engine and session
  models.py        Subject, StoredFile, Setting
  schemas.py       request/response models (Pydantic)
  routers/         HTTP layer: subjects, files, settings
  services/
    storage.py     file validation (extension + real content) and disk storage
    gemini.py      ALL calls to Gemini live here (easy to replace)
    processing.py  background text extraction (UC-04)
    ai_tasks.py    topics (UC-05) and summaries (UC-06)
    api_key.py     API key storage and masking
tests/             59 tests, Gemini is mocked
samples/           sample study material and old exams
scripts/           smoke_test.py (real end-to-end test)
```

## Security notes

- Files are validated by real content (magic bytes), limited in size, and saved with a generated name.
- The API key is never returned in full and never logged. `GEMINI_API_KEY` in the environment has priority over the saved one.
- The key saved from the API is stored in the local SQLite database in plain text. This is acceptable for a single-user local app; encrypt it or use a secret manager before deploying publicly.
- Never commit `.env` or `data/` (already in `.gitignore`).

## Study-material bank

The study-material bank splits processed material files into searchable pieces and groups them into topics and subtopics.

- `POST /subjects/{id}/bank/build?confirm=false` starts a background rebuild.
- `GET /subjects/{id}/bank` returns the topic tree and build status.
- `GET /subjects/{id}/bank/search?q=ATP&limit=5` searches the bank locally with SQLite FTS5.
- Bank pieces can be inspected, moved and edited through the `/pieces` and `/bank` endpoints.

Gemini receives only short previews when available. If no API key or Gemini is unavailable, the bank uses the Markdown heading structure as a deterministic fallback.

## Knowledge answers

Exam questions can be answered against the processed study-material bank:

- `POST /subjects/{id}/answers/build` generates answers for all subject questions.
- `POST /questions/{id}/answer` generates or replaces one answer.
- `GET /subjects/{id}/answers` lists generated answers and evidence.
- `PATCH /answers/{id}` allows manual correction of an answer.

Answers are classified as `verified`, `supported`, or `missing`. Evidence is limited to exact excerpts from candidate bank pieces, and Gemini never receives the full material. Manual answers set `origin = manual`.
