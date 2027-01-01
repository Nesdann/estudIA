from fastapi import APIRouter, Depends, HTTPException, Response
from datetime import datetime, timezone
import math
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Setting
from ..schemas import (
    ApiKeyIn,
    ApiKeyStatus,
    GeminiModelConfig,
    GeminiModelConfigIn,
    QuestionScoreWeightsIn,
    QuestionScoreWeightsOut,
)
from ..services import api_key as keys
from ..services import gemini
from ..services.question_frequency import (
    get_question_score_weights,
    reset_question_score_weights,
    save_question_score_weights,
)

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/gemini-progress")
def get_gemini_progress():
    """Expose persistent usage and runtime counters without revealing the API key."""
    return gemini.get_runtime_stats()


def _status(db: Session) -> ApiKeyStatus:
    key = keys.get_api_key(db)
    if not key:
        return ApiKeyStatus(configured=False)
    return ApiKeyStatus(configured=True, masked=keys.mask(key), source=keys.source(db))


@router.get("/api-key", response_model=ApiKeyStatus)
def get_status(db: Session = Depends(get_db)):
    return _status(db)


@router.put("/api-key", response_model=ApiKeyStatus)
def set_api_key(body: ApiKeyIn, db: Session = Depends(get_db)):
    try:
        gemini.validate_key(body.api_key)  # UC-01: validate before saving
    except gemini.GeminiLimitError as e:
        retry_after = max(1, math.ceil((e.retry_at - datetime.now(timezone.utc)).total_seconds()))
        raise HTTPException(429, str(e), headers={"Retry-After": str(retry_after)})
    except gemini.GeminiError as e:
        raise HTTPException(400 if not e.retryable else 503, str(e))
    keys.save_api_key(db, body.api_key)
    return _status(db)


@router.delete("/api-key", status_code=204)
def remove_api_key(db: Session = Depends(get_db)):
    keys.delete_api_key(db)
    return Response(status_code=204)


def _model_config(db: Session) -> GeminiModelConfig:
    primary = db.get(Setting, gemini.MODEL_SETTING)
    fallback = db.get(Setting, gemini.FALLBACK_MODEL_SETTING)
    source = "database" if primary or fallback else "environment/default"
    return GeminiModelConfig(
        model=gemini.settings.gemini_model,
        fallback_model=gemini.settings.gemini_fallback_model,
        source=source,
    )


@router.get("/gemini-model", response_model=GeminiModelConfig)
def get_gemini_model(db: Session = Depends(get_db)):
    return _model_config(db)


@router.put("/gemini-model", response_model=GeminiModelConfig)
def set_gemini_model(body: GeminiModelConfigIn, db: Session = Depends(get_db)):
    model = body.model.strip()
    fallback = body.fallback_model.strip() if body.fallback_model else None
    if not model:
        raise HTTPException(422, "El identificador del modelo principal no puede estar vacío.")
    if fallback == model:
        raise HTTPException(422, "El modelo alternativo debe ser distinto del principal.")
    gemini.save_model_preferences(db, model, fallback)
    return _model_config(db)


@router.delete("/gemini-model", response_model=GeminiModelConfig)
def reset_gemini_model(db: Session = Depends(get_db)):
    gemini.reset_model_preferences(db)
    return _model_config(db)


def _question_score_config(db: Session) -> QuestionScoreWeightsOut:
    weights, source = get_question_score_weights(db)
    return QuestionScoreWeightsOut(**weights, source=source)


@router.get("/question-score", response_model=QuestionScoreWeightsOut)
def get_question_score_config(db: Session = Depends(get_db)):
    return _question_score_config(db)


@router.put("/question-score", response_model=QuestionScoreWeightsOut)
def set_question_score_config(
    body: QuestionScoreWeightsIn,
    db: Session = Depends(get_db),
):
    save_question_score_weights(db, body.model_dump())
    return _question_score_config(db)


@router.delete("/question-score", response_model=QuestionScoreWeightsOut)
def reset_question_score_config(db: Session = Depends(get_db)):
    reset_question_score_weights(db)
    return _question_score_config(db)


@router.get("", include_in_schema=False)
def settings_page(db: Session = Depends(get_db)):
    return {"page": "Ajustes", "API Key": True, "Gemini settings": True, "api_key": _status(db).model_dump(), "gemini_settings": {}}
