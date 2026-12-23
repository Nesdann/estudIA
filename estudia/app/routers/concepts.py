"""Concept grouping and topic/subtopic classification endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import KnowledgeConcept
from ..schemas import KnowledgeConceptEdit, KnowledgeConceptMerge, KnowledgeConceptOut
from ..services.concept_classification import (
    classify_exact_and_fallback,
    group_exact_concepts,
    merge_concept,
    group_similar_concepts,
)
from ._common import subject_or_404

router = APIRouter(tags=["concepts"])


def _concept_or_404(db: Session, concept_id: int) -> KnowledgeConcept:
    concept = db.get(KnowledgeConcept, concept_id)
    if concept is None:
        raise HTTPException(404, "Knowledge concept not found.")
    return concept


@router.post("/subjects/{subject_id}/concepts/classify", response_model=list[KnowledgeConceptOut])
def classify_subject_concepts(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    classified = classify_exact_and_fallback(db, subject_id)
    grouped = group_exact_concepts(db, subject_id)
    return group_similar_concepts(db, subject_id)


@router.get("/subjects/{subject_id}/concepts", response_model=list[KnowledgeConceptOut])
def list_concepts(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    return db.scalars(
        select(KnowledgeConcept)
        .where(KnowledgeConcept.subject_id == subject_id)
        .order_by(KnowledgeConcept.id)
    ).all()


@router.get("/subjects/{subject_id}/concepts/unclassified", response_model=list[KnowledgeConceptOut])
def unclassified_concepts(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    return db.scalars(
        select(KnowledgeConcept).where(
            KnowledgeConcept.subject_id == subject_id,
            KnowledgeConcept.status.in_(["unclassified", "needs_review"]),
        ).order_by(KnowledgeConcept.id)
    ).all()


@router.patch("/concepts/{concept_id}", response_model=KnowledgeConceptOut)
def edit_concept(concept_id: int, body: KnowledgeConceptEdit, db: Session = Depends(get_db)):
    concept = _concept_or_404(db, concept_id)
    if body.name is not None:
        concept.name = " ".join(body.name.strip().split())[:100]
    if body.description is not None:
        concept.description = body.description
    if body.subtopic_id is not None:
        from ..models import BankSubtopic
        subtopic = db.get(BankSubtopic, body.subtopic_id)
        if subtopic is None or subtopic.topic.subject_id != concept.subject_id:
            raise HTTPException(404, "Bank subtopic not found in this subject.")
        concept.subtopic_id = subtopic.id
    elif body.status == "unclassified":
        concept.subtopic_id = None
    concept.status = body.status
    concept.confidence = body.confidence
    concept.origin = "manual"
    db.commit()
    db.refresh(concept)
    return concept


@router.post("/concepts/{concept_id}/merge", response_model=KnowledgeConceptOut)
def merge_subject_concept(concept_id: int, body: KnowledgeConceptMerge, db: Session = Depends(get_db)):
    source = _concept_or_404(db, concept_id)
    target = _concept_or_404(db, body.into_id)
    if source.subject_id != target.subject_id:
        raise HTTPException(404, "Target concept not found in this subject.")
    if source.id == target.id:
        raise HTTPException(409, "A concept cannot be merged into itself.")
    try:
        return merge_concept(db, source.id, target.id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
