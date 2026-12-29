from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Summary
from ..schemas import SummaryIn, SummaryOut, SummaryResult
from ..services import ai_tasks
from ._common import ai_errors, subject_or_404

router = APIRouter(tags=["summaries"])


def _summary_or_404(db: Session, summary_id: int) -> Summary:
    summary = db.get(Summary, summary_id)
    if summary is None:
        raise HTTPException(404, "Summary not found.")
    return summary


def _summary_out(db: Session, summary: Summary) -> SummaryOut:
    result = SummaryOut.model_validate(summary).model_dump()
    result["topic_questions"] = ai_tasks.summary_topic_questions(
        db, summary.subject_id, summary.topics_included or []
    )
    return SummaryOut.model_validate(result)


@router.post("/subjects/{subject_id}/summaries", response_model=SummaryResult, status_code=201)
def create_summary(
    subject_id: int, body: SummaryIn | None = None, db: Session = Depends(get_db)
):
    """UC-06. Optional body: {"topic_ids": [1, 2]}. Without it, all topics are used."""
    subject = subject_or_404(db, subject_id)
    with ai_errors():
        summary, warnings = ai_tasks.generate_summary(
            db, subject, body.topic_ids if body else None
        )
    return SummaryResult(summary=_summary_out(db, summary), warnings=warnings)


@router.post("/subjects/{subject_id}/summaries/prioritized", response_model=SummaryResult, status_code=201)
def create_prioritized_summary(subject_id: int, body: SummaryIn | None = None, db: Session = Depends(get_db)):
    return create_summary(subject_id, body, db)


@router.get("/subjects/{subject_id}/summaries", response_model=list[SummaryOut])
def list_summaries(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    summaries = db.scalars(
        select(Summary)
        .where(Summary.subject_id == subject_id)
        .order_by(Summary.created_at.desc(), Summary.id.desc())
    ).all()
    return [_summary_out(db, summary) for summary in summaries]


@router.get("/summaries/{summary_id}", response_model=SummaryOut)
def get_summary(summary_id: int, db: Session = Depends(get_db)):
    return _summary_out(db, _summary_or_404(db, summary_id))


@router.delete("/summaries/{summary_id}", status_code=204)
def delete_summary(summary_id: int, db: Session = Depends(get_db)):
    db.delete(_summary_or_404(db, summary_id))
    db.commit()
    return Response(status_code=204)


@router.get("/subjects/{subject_id}/reports")
def list_reports(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    rows = db.scalars(select(Summary).where(Summary.subject_id == subject_id).order_by(Summary.created_at.desc())).all()
    return {"reports": [_summary_out(db, row).model_dump() for row in rows], "Topics analysis": True, "Summary": True, "Mock exam": True}
