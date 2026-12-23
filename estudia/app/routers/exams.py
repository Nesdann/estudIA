from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Exam, ExamQuestion, StoredFile
from ..schemas import ExamEdit, ExamOut, ExamQuestionEdit, ExamQuestionOut
from ..services.exam_extraction import extract_exam, get_exam, update_exam, update_question
from ..routers._common import ai_errors, subject_or_404

router = APIRouter(tags=["exams"])


def _exam_or_404(db: Session, exam_id: int) -> Exam:
    exam = db.get(Exam, exam_id)
    if exam is None:
        raise HTTPException(404, "Exam not found.")
    return exam


def _question_or_404(db: Session, question_id: int) -> ExamQuestion:
    question = db.get(ExamQuestion, question_id)
    if question is None:
        raise HTTPException(404, "Exam question not found.")
    return question


@router.get("/subjects/{subject_id}/exams", response_model=list[ExamOut] | dict)
def list_exams(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    exams = db.scalars(
        select(Exam)
        .where(Exam.subject_id == subject_id)
        .order_by(Exam.year.desc().nulls_last(), Exam.created_at.desc())
    ).all()
    if not exams:
        return {"Exams": [], "Results": True}
    return [ExamOut.model_validate(exam).model_dump() for exam in exams]


@router.get("/exams/{exam_id}", response_model=ExamOut)
def get_exam_detail(exam_id: int, db: Session = Depends(get_db)):
    return _exam_or_404(db, exam_id)


@router.post("/exams/{exam_id}/extract", response_model=ExamOut)
def retry_exam_extraction(exam_id: int, db: Session = Depends(get_db)):
    exam = _exam_or_404(db, exam_id)
    file = db.get(StoredFile, exam.file_id)
    if file is None:
        raise HTTPException(404, "Exam file not found.")
    if file.status != "processed" or not file.extracted_text:
        raise HTTPException(409, "The exam text is not processed yet.")
    with ai_errors():
        return extract_exam(db, file)


@router.post("/files/{file_id}/extract-exam", response_model=ExamOut)
def extract_exam_file(file_id: int, db: Session = Depends(get_db)):
    file = db.get(StoredFile, file_id)
    if file is None:
        raise HTTPException(404, "File not found.")
    if file.kind != "exam":
        raise HTTPException(422, "The file is not marked as an exam.")
    if file.status != "processed" or not file.extracted_text:
        raise HTTPException(409, "The exam text is not processed yet.")

    exam = get_exam(db, file.id)
    if exam is not None:
        with ai_errors():
            return extract_exam(db, file)
    with ai_errors():
        return extract_exam(db, file)


@router.patch("/exams/{exam_id}", response_model=ExamOut)
def edit_exam(exam_id: int, body: ExamEdit, db: Session = Depends(get_db)):
    exam = _exam_or_404(db, exam_id)
    exam = update_exam(db, exam, body)
    return exam


@router.patch("/exam-questions/{question_id}", response_model=ExamQuestionOut)
def edit_exam_question(
    question_id: int,
    body: ExamQuestionEdit,
    db: Session = Depends(get_db),
):
    question = _question_or_404(db, question_id)
    return update_question(db, question, body)


@router.post("/exams/{exam_id}/confirm", response_model=ExamOut)
def confirm_exam(exam_id: int, db: Session = Depends(get_db)):
    exam = _exam_or_404(db, exam_id)
    for question in exam.questions:
        if question.status == "pending":
            question.status = "confirmed"
    exam.status = "confirmed"
    exam.error = None
    db.commit()
    db.refresh(exam)
    return exam
