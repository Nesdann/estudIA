from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import ApiKeyIn, ApiKeyStatus
from ..services import api_key as keys
from ..services import gemini

router = APIRouter(prefix="/settings", tags=["settings"])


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
    except gemini.GeminiError as e:
        raise HTTPException(400 if not e.retryable else 503, str(e))
    keys.save_api_key(db, body.api_key)
    return _status(db)


@router.delete("/api-key", status_code=204)
def remove_api_key(db: Session = Depends(get_db)):
    keys.delete_api_key(db)
    return Response(status_code=204)


@router.get("", include_in_schema=False)
def settings_page(db: Session = Depends(get_db)):
    return {"page": "Ajustes", "API Key": True, "Gemini settings": True, "api_key": _status(db).model_dump(), "gemini_settings": {}}
