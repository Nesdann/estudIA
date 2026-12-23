"""Mock exam generation and retrieval endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import MockExam
from ..schemas import MockExamIn, MockExamOut, MockExamResult
from ..services import ai_tasks
from ._common import ai_errors, subject_or_404

router = APIRouter(tags=["mock exams"])


def _mock_exam_or_404(db: Session, mock_exam_id: int) -> MockExam:
    mock_exam = db.get(MockExam, mock_exam_id)
    if mock_exam is None:
        raise HTTPException(404, "Mock exam not found.")
    return mock_exam


@router.post("/subjects/{subject_id}/mock-exams", response_model=MockExamResult, status_code=201)
def generate_mock_exam(subject_id: int, body: MockExamIn | None = None, db: Session = Depends(get_db)):
    subject = subject_or_404(db, subject_id)
    options = body or MockExamIn()
    with ai_errors():
        mock_exam, warnings = ai_tasks.generate_mock_exam(
            db,
            subject,
            options.question_count,
            options.question_types,
            options.topic_ids,
            options.strictness,
        )
    return MockExamResult(mock_exam=mock_exam, warnings=warnings)


@router.post("/subjects/{subject_id}/mock-exams/generate", response_model=MockExamResult, status_code=201)
def generate_mock_exam_alias(subject_id: int, body: MockExamIn | None = None, db: Session = Depends(get_db)):
    return generate_mock_exam(subject_id, body, db)


@router.get("/subjects/{subject_id}/mock-exams", response_model=list[MockExamOut])
def list_mock_exams(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    return db.scalars(
        select(MockExam)
        .where(MockExam.subject_id == subject_id)
        .order_by(MockExam.created_at.desc(), MockExam.id.desc())
    ).all()


@router.get("/mock-exams/{mock_exam_id}", response_model=MockExamOut)
def get_mock_exam(mock_exam_id: int, db: Session = Depends(get_db)):
    return _mock_exam_or_404(db, mock_exam_id)


@router.delete("/mock-exams/{mock_exam_id}", status_code=204)
def delete_mock_exam(mock_exam_id: int, db: Session = Depends(get_db)):
    db.delete(_mock_exam_or_404(db, mock_exam_id))
    db.commit()
    return Response(status_code=204)
