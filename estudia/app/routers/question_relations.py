"""Question equivalence and relationship API."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ExamQuestion, QuestionRelation
from ..schemas import QuestionRelationEdit, QuestionRelationOut
from ..services.question_relations import build_question_relations
from ._common import subject_or_404

router = APIRouter(tags=["question relations"])


def _relation_or_404(db: Session, relation_id: int) -> QuestionRelation:
    relation = db.get(QuestionRelation, relation_id)
    if relation is None:
        raise HTTPException(404, "Question relation not found.")
    return relation


@router.post("/subjects/{subject_id}/questions/relations/build", response_model=list[QuestionRelationOut])
def build_relations(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    return build_question_relations(db, subject_id)


@router.get("/subjects/{subject_id}/questions/relations", response_model=list[QuestionRelationOut])
def list_relations(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    return db.scalars(
        select(QuestionRelation)
        .where(QuestionRelation.subject_id == subject_id)
        .order_by(QuestionRelation.score.desc(), QuestionRelation.id)
    ).all()


@router.get("/questions/{question_id}/relations", response_model=list[QuestionRelationOut])
def question_relations(question_id: int, db: Session = Depends(get_db)):
    question = db.get(ExamQuestion, question_id)
    if question is None:
        raise HTTPException(404, "Exam question not found.")
    return db.scalars(
        select(QuestionRelation).where(
            (QuestionRelation.source_question_id == question_id)
            | (QuestionRelation.target_question_id == question_id)
        ).order_by(QuestionRelation.score.desc(), QuestionRelation.id)
    ).all()


@router.patch("/question-relations/{relation_id}", response_model=QuestionRelationOut)
def edit_relation(relation_id: int, body: QuestionRelationEdit, db: Session = Depends(get_db)):
    relation = _relation_or_404(db, relation_id)

    if body.canonical_question_id is not None:
        question = db.get(ExamQuestion, body.canonical_question_id)
        if question is None:
            raise HTTPException(404, "Canonical question not found.")
        if question.exam.subject_id != relation.subject_id:
            raise HTTPException(404, "Canonical question not found in this subject.")
        if question.id not in {relation.source_question_id, relation.target_question_id}:
            raise HTTPException(422, "The canonical question must belong to this relation.")

    relation.relationship = body.relationship
    relation.status = body.status
    relation.confidence = body.confidence
    relation.canonical_question_id = body.canonical_question_id
    relation.reason = body.reason.strip()
    relation.method = "manual"
    db.commit()
    db.refresh(relation)
    return relation
