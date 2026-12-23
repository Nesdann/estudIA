"""Evidence-based answer and concept endpoints."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ExamQuestion, KnowledgeAnswer
from ..schemas import KnowledgeAnswerEdit, KnowledgeAnswerOut
from ..services.answer_bank import generate_answer, run_subject_answers
from ._common import subject_or_404

router = APIRouter(tags=["answers"])


def _answer_or_404(db: Session, answer_id: int) -> KnowledgeAnswer:
    answer = db.get(KnowledgeAnswer, answer_id)
    if answer is None:
        raise HTTPException(404, "Knowledge answer not found.")
    return answer


@router.post("/subjects/{subject_id}/answers/build", status_code=202)
def build_answers(subject_id: int, background: BackgroundTasks, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    questions = db.scalars(
        select(ExamQuestion).join(ExamQuestion.exam).where(
            ExamQuestion.exam.has(subject_id=subject_id)
        )
    ).all()
    if not questions:
        raise HTTPException(409, "No exam questions exist for this subject.")
    background.add_task(run_subject_answers, subject_id)
    return {"status": "running", "question_count": len(questions)}


@router.post("/questions/{question_id}/answer", response_model=KnowledgeAnswerOut)
def build_one_answer(question_id: int, db: Session = Depends(get_db)):
    question = db.get(ExamQuestion, question_id)
    if question is None:
        raise HTTPException(404, "Exam question not found.")
    return generate_answer(db, question)


@router.get("/subjects/{subject_id}/answers", response_model=list[KnowledgeAnswerOut])
def list_answers(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    return db.scalars(
        select(KnowledgeAnswer)
        .where(KnowledgeAnswer.subject_id == subject_id)
        .order_by(KnowledgeAnswer.id)
    ).all()


@router.get("/questions/{question_id}/answer", response_model=KnowledgeAnswerOut)
def get_answer(question_id: int, db: Session = Depends(get_db)):
    answer = db.scalars(select(KnowledgeAnswer).where(KnowledgeAnswer.question_id == question_id)).first()
    if answer is None:
        raise HTTPException(404, "Knowledge answer not found.")
    return answer


@router.patch("/answers/{answer_id}", response_model=KnowledgeAnswerOut)
def edit_answer(answer_id: int, body: KnowledgeAnswerEdit, db: Session = Depends(get_db)):
    answer = _answer_or_404(db, answer_id)
    answer.content = body.content.strip()
    answer.status = body.status
    answer.confidence = body.confidence
    answer.concepts = [" ".join(concept.strip().split())[:100] for concept in body.concepts if concept.strip()]
    answer.origin = "manual"
    answer.error = None
    db.commit()
    db.refresh(answer)
    return answer
