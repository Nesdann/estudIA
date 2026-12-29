"""Mock exam generation and retrieval endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import MockExam, MockExamAttempt
from ..models import MockExamQuestionReport
from ..schemas import (
    MockExamAnswerKeyQuestionOut,
    MockExamAttemptIn,
    MockExamAttemptSubmittedOut,
    MockExamGradeOut,
    MockExamIn,
    MockExamOut,
    MockExamQuestionReportIn,
    MockExamQuestionReportOut,
    MockExamResult,
)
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


@router.post(
    "/mock-exams/{mock_exam_id}/attempts",
    response_model=MockExamAttemptSubmittedOut,
    status_code=201,
)
def submit_mock_exam_attempt(
    mock_exam_id: int,
    body: MockExamAttemptIn,
    db: Session = Depends(get_db),
):
    mock_exam = _mock_exam_or_404(db, mock_exam_id)
    questions = mock_exam.questions or []
    expected_numbers = {question["number"] for question in questions}
    submitted_numbers = {answer.number for answer in body.answers}
    if submitted_numbers != expected_numbers:
        raise HTTPException(422, "Debe enviarse una respuesta, incluso vacía, para cada pregunta del simulacro.")

    attempt = MockExamAttempt(
        mock_exam_id=mock_exam.id,
        answers=[answer.model_dump() for answer in body.answers],
        status="submitted",
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    submitted_by_number = {answer["number"]: answer["response"] for answer in attempt.answers}
    answer_key = [
        MockExamAnswerKeyQuestionOut(
            number=question["number"],
            question=question["question"],
            user_answer=submitted_by_number[question["number"]],
            answer=question.get("answer", ""),
            explanation=question.get("explanation", ""),
            verification_status=question.get("verification_status", "unverified"),
            verification_note=question.get("verification_note", ""),
            source_evidence=question.get("source_evidence", []),
            answer_reported=question.get("answer_reported", False),
        )
        for question in questions
    ]
    return MockExamAttemptSubmittedOut(
        attempt_id=attempt.id,
        mock_exam_id=mock_exam.id,
        status=attempt.status,
        questions=answer_key,
    )


@router.post(
    "/mock-exams/{mock_exam_id}/attempts/{attempt_id}/grade",
    response_model=MockExamGradeOut,
)
def grade_mock_exam_attempt(
    mock_exam_id: int,
    attempt_id: int,
    db: Session = Depends(get_db),
):
    mock_exam = _mock_exam_or_404(db, mock_exam_id)
    attempt = db.get(MockExamAttempt, attempt_id)
    if attempt is None or attempt.mock_exam_id != mock_exam.id:
        raise HTTPException(404, "Submitted attempt not found.")
    with ai_errors():
        graded = ai_tasks.grade_mock_exam_attempt(db, mock_exam, attempt)
    return MockExamGradeOut(
        attempt_id=graded.id,
        status=graded.status,
        score=graded.score or 0,
        evaluations=graded.evaluations or [],
    )


@router.post(
    "/mock-exams/{mock_exam_id}/questions/{question_number}/report",
    response_model=MockExamQuestionReportOut,
    status_code=201,
)
def report_mock_exam_answer(
    mock_exam_id: int,
    question_number: int,
    body: MockExamQuestionReportIn | None = None,
    db: Session = Depends(get_db),
):
    mock_exam = _mock_exam_or_404(db, mock_exam_id)
    submitted_attempt = db.scalars(
        select(MockExamAttempt)
        .where(MockExamAttempt.mock_exam_id == mock_exam.id)
        .order_by(MockExamAttempt.created_at.desc(), MockExamAttempt.id.desc())
    ).first()
    if submitted_attempt is None:
        raise HTTPException(409, "Primero terminá y enviá el simulacro para informar una respuesta.")
    with ai_errors():
        report = ai_tasks.report_mock_exam_answer(
            db,
            mock_exam,
            question_number,
            (body.reason.strip() if body else ""),
        )
    return MockExamQuestionReportOut(
        report_id=report.id,
        question_number=report.question_number,
        status=report.status,
        reason=report.reason,
        original_answer=report.original_answer,
        proposed_answer=report.proposed_answer,
        proposed_explanation=report.proposed_explanation,
        verification_status=report.verification_status,
        verification_note=report.verification_note,
        source_evidence=report.source_evidence or [],
    )


@router.delete("/mock-exams/{mock_exam_id}", status_code=204)
def delete_mock_exam(mock_exam_id: int, db: Session = Depends(get_db)):
    db.delete(_mock_exam_or_404(db, mock_exam_id))
    db.commit()
    return Response(status_code=204)
