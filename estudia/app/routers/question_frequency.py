"""Frequency and recency ranking endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ExamQuestion, QuestionFrequency, QuestionOccurrence
from ..schemas import QuestionFrequencyOut, QuestionOccurrenceOut, QuestionYearCountOut
from ..services.question_frequency import calculate_question_frequency
from ._common import subject_or_404

router = APIRouter(tags=["question frequency"])


@router.post("/subjects/{subject_id}/questions/frequency/calculate", response_model=list[QuestionFrequencyOut])
def calculate_frequency(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    rows = calculate_question_frequency(db, subject_id)
    result = []
    for row in rows:
        question = db.get(ExamQuestion, row.canonical_question_id)
        result.append(QuestionFrequencyOut(
            canonical_question_id=row.canonical_question_id,
            canonical_question=question.text if question else "",
            known_frequency=row.known_frequency,
            unknown_frequency=row.unknown_frequency,
            year_counts=[QuestionYearCountOut(**item) for item in (row.year_counts or [])],
            recency_weight=row.recency_weight,
            final_weight=row.final_weight,
        ))
    return result


@router.get("/subjects/{subject_id}/questions/frequency", response_model=list[QuestionFrequencyOut])
def get_frequency(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    rows = db.scalars(
        select(QuestionFrequency)
        .where(QuestionFrequency.subject_id == subject_id)
        .order_by(QuestionFrequency.final_weight.desc(), QuestionFrequency.known_frequency.desc(), QuestionFrequency.canonical_question_id)
    ).all()
    result = []
    for row in rows:
        question = db.get(ExamQuestion, row.canonical_question_id)
        result.append(QuestionFrequencyOut(
            canonical_question_id=row.canonical_question_id,
            canonical_question=question.text if question else "",
            known_frequency=row.known_frequency,
            unknown_frequency=row.unknown_frequency,
            year_counts=[QuestionYearCountOut(**item) for item in (row.year_counts or [])],
            recency_weight=row.recency_weight,
            final_weight=row.final_weight,
        ))
    return result


@router.get("/subjects/{subject_id}/questions/occurrences", response_model=list[QuestionOccurrenceOut])
def get_occurrences(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    rows = db.scalars(
        select(QuestionOccurrence)
        .where(QuestionOccurrence.subject_id == subject_id)
        .order_by(QuestionOccurrence.year.desc().nulls_last(), QuestionOccurrence.exam_id)
    ).all()
    return [QuestionOccurrenceOut(
        canonical_question_id=row.canonical_question_id,
        question_id=row.question_id,
        exam_id=row.exam_id,
        year=row.year,
    ) for row in rows]
