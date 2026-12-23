from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import TopicOut, TopicsResult
from ..services import ai_tasks
from ._common import ai_errors, subject_or_404

router = APIRouter(tags=["topics"])


@router.post("/subjects/{subject_id}/topics/analyze", response_model=TopicsResult)
def analyze_topics(subject_id: int, db: Session = Depends(get_db)):
    """UC-05. Replaces any previous analysis of the subject."""
    subject = subject_or_404(db, subject_id)
    with ai_errors():
        topics, warnings = ai_tasks.analyze_topics(db, subject)
    return TopicsResult(topics=topics, warnings=warnings)


@router.get("/subjects/{subject_id}/topics", response_model=list[TopicOut])
def list_topics(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    return ai_tasks.list_topics(db, subject_id)
