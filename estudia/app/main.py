from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .db import SessionLocal, init_db
from .routers import answers, bank, concepts, exams, files, mock_exams, question_frequency, question_relations, settings, subjects, summaries, topics
from .services.gemini import load_model_preferences


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        load_model_preferences(db)
    yield


app = FastAPI(title="estudIA", version="0.1.0", lifespan=lifespan)
app.include_router(subjects.router)
app.include_router(files.router)
app.include_router(settings.router)
app.include_router(topics.router)
app.include_router(summaries.router)
app.include_router(exams.router)
app.include_router(bank.router)
app.include_router(answers.router)
app.include_router(concepts.router)
app.include_router(question_relations.router)
app.include_router(question_frequency.router)
app.include_router(mock_exams.router)


@app.get("/health")
def health():
    return {"status": "ok"}


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_FRONTEND_DIR = _PROJECT_ROOT / "frontend"
_UI_FILE = _FRONTEND_DIR / "index.html"


app.mount("/frontend", StaticFiles(directory=_FRONTEND_DIR), name="frontend")


@app.get("/ui")
@app.get("/ui/")
def ui():
    return FileResponse(_UI_FILE)
