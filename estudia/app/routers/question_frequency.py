"""Frequency and recency ranking endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Exam, ExamQuestion, QuestionFrequency, QuestionOccurrence, QuestionRelation, StoredFile
from ..schemas import QuestionFrequencyOut, QuestionOccurrenceEvidenceOut, QuestionOccurrenceOut, QuestionYearCountOut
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
            score_breakdown=row.score_breakdown or {},
            topic_weights=row.topic_weights or {},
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
            score_breakdown=row.score_breakdown or {},
            topic_weights=row.topic_weights or {},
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
    relations = db.scalars(
        select(QuestionRelation).where(
            QuestionRelation.subject_id == subject_id,
            QuestionRelation.relationship == "equivalent",
            QuestionRelation.status == "confirmed",
        )
    ).all()
    relation_by_pair = {
        frozenset((relation.source_question_id, relation.target_question_id)): relation
        for relation in relations
    }
    question_ids = {
        question_id
        for row in rows
        for question_id in (row.evidence_question_ids or [row.question_id])
    }
    questions = db.scalars(select(ExamQuestion).where(ExamQuestion.id.in_(question_ids))).all() if question_ids else []
    question_by_id = {question.id: question for question in questions}

    result = []
    for row in rows:
        exam = db.get(Exam, row.exam_id)
        stored_file = db.get(StoredFile, exam.file_id) if exam else None
        exam_name = (exam.name if exam else None) or (stored_file.original_name if stored_file else f"Examen {row.exam_id}")
        evidence = []
        for question_id in row.evidence_question_ids or [row.question_id]:
            question = question_by_id.get(question_id)
            if question is None:
                continue
            relation = relation_by_pair.get(frozenset((row.canonical_question_id, question_id)))
            if question_id == row.canonical_question_id:
                match_method, match_score = "canonical", 100
                match_reason = "Enunciado de referencia del grupo."
            elif relation:
                match_method, match_score = relation.method, relation.score
                match_reason = relation.reason or (
                    "Coincidencia exacta confirmada." if relation.method == "exact"
                    else "Equivalencia confirmada sin detalle adicional."
                )
            else:
                match_method, match_score = "transitive", 0
                match_reason = "Incluida por una cadena de equivalencias confirmadas; revisar que el grupo no mezcle preguntas distintas."
            evidence.append(QuestionOccurrenceEvidenceOut(
                question_id=question.id,
                number=question.number,
                text=question.text,
                context=question.context,
                match_method=match_method,
                match_score=match_score,
                match_reason=match_reason,
            ))
        result.append(QuestionOccurrenceOut(
            canonical_question_id=row.canonical_question_id,
            question_id=row.question_id,
            exam_id=row.exam_id,
            year=row.year,
            exam_name=exam_name,
            evidence=evidence,
            topic_weights=row.topic_weights or {},
        ))
    return result
