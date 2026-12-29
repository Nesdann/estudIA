"""Structured extraction of exam metadata and individual questions."""

import re

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import Exam, ExamQuestion, StoredFile
from . import gemini
from .api_key import get_api_key


class ExtractedQuestion(BaseModel):
    number: str | None = None
    text: str = Field(min_length=1)
    context: str = ""
    confidence: str = "medium"


class ExamExtraction(BaseModel):
    name: str | None = None
    year: int | None = Field(default=None, ge=1900, le=2100)
    questions: list[ExtractedQuestion] = []


_SUBPART_MARKER = re.compile(r"(?im)(?:^|\n)[ \t]*(?:\(([a-z])\)|([a-z])[).])[ \t]+")


def split_subquestions(text: str) -> list[tuple[str, str, str]]:
    """Split line-structured a/b/c parts into (label, shared stem, part text)."""
    markers = list(_SUBPART_MARKER.finditer(text))
    labels = [(match.group(1) or match.group(2)).lower() for match in markers]
    if len(markers) < 2 or any(ord(b) != ord(a) + 1 for a, b in zip(labels, labels[1:])):
        return []

    stem = text[:markers[0].start()].strip()
    parts = []
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        part_text = text[marker.end():end].strip()
        if not part_text:
            return []
        parts.append((labels[index], stem, part_text))
    return parts


def get_exam(db: Session, file_id: int) -> Exam | None:
    return db.scalars(select(Exam).where(Exam.file_id == file_id)).first()


def extract_exam(db: Session, file: StoredFile) -> Exam:
    if not file.extracted_text:
        raise gemini.GeminiError(
            "The exam text has not been processed yet.", retryable=True
        )

    exam = get_exam(db, file.id)
    if exam is None:
        exam = Exam(
            file_id=file.id,
            subject_id=file.subject_id,
            status="pending",
        )
        db.add(exam)
        db.flush()

    key = get_api_key(db)
    if not key:
        exam.status = "pending"
        exam.error = "No Gemini API key configured. Add it and retry."
        db.commit()
        db.refresh(exam)
        raise gemini.GeminiError(exam.error, retryable=True)

    prompt = f"""Extract structured information from this exam document.

Rules:
- Extract only the student questions or exercises. Do not include solutions, answers, evaluation criteria, headings, or general instructions.
- Split points with several subquestions into individual questions.
- For each subquestion, preserve the common context needed to answer it.
- Preserve the original question wording as faithfully as possible.
- Extract the exam name or number if it is written in the document.
- Extract the year only if it is explicit. Never guess it. Use null if there is no reliable year.
- Do not translate or add information.
- If the document does not clearly contain questions, return an empty questions array.
- Write the answer ONLY as JSON using this exact shape:
  {{"name":"... or null","year":2025,"questions":[{{"number":"1A or null","text":"question text","context":"shared context or empty string","confidence":"high or medium"}}]}}

EXAM TEXT:
{file.extracted_text}
"""

    try:
        result = gemini.generate_json(key, prompt, ExamExtraction)
    except gemini.GeminiError as e:
        exam.status = "pending"
        exam.error = str(e)
        db.commit()
        db.refresh(exam)
        raise

    exam.name = result.name.strip()[:200] if result.name else None
    exam.year = result.year
    exam.status = "pending"
    exam.error = None

    db.execute(delete(ExamQuestion).where(ExamQuestion.exam_id == exam.id))

    seen: set[str] = set()
    for item in result.questions:
        text = item.text.strip()
        if not text:
            continue
        confidence = item.confidence.lower()
        if confidence not in {"low", "medium", "high"}:
            confidence = "medium"
        parts = split_subquestions(text) or [("", "", text)]
        for label, stem, part_text in parts:
            context = " ".join(value for value in (item.context.strip(), stem) if value)
            normalized = re.sub(r"\W+", " ", f"{context} {part_text}".casefold()).strip()
            if normalized in seen:
                continue
            seen.add(normalized)
            number = item.number.strip() if item.number else None
            if label and number:
                number = re.sub(r"(?<=\d)[a-z]$", "", number, flags=re.IGNORECASE)
                if not number.casefold().endswith(label):
                    number = f"{number}{label.upper()}"
            elif label and not number:
                number = label.upper()
            db.add(ExamQuestion(
                exam_id=exam.id,
                number=number[:50] if number else None,
                text=part_text,
                context=context,
                status="pending",
                confidence=confidence,
            ))

    if not result.questions:
        exam.status = "pending"
        exam.error = "No questions could be extracted. Review the document and retry."
    elif all(q.confidence == "low" for q in result.questions):
        exam.status = "pending"
        exam.error = "The extraction has low confidence and should be reviewed."
    else:
        exam.status = "pending"
        exam.error = None

    db.commit()
    db.refresh(exam)
    return exam


def update_exam(db: Session, exam: Exam, body) -> Exam:
    exam.name = body.name
    exam.year = body.year
    exam.status = "pending"
    exam.error = None
    db.commit()
    db.refresh(exam)
    return exam


def update_question(db: Session, question: ExamQuestion, body) -> ExamQuestion:
    question.number = body.number
    question.text = body.text.strip()
    question.context = body.context.strip()
    question.status = body.status
    db.commit()
    db.refresh(question)

    exam = question.exam
    exam.status = "confirmed" if all(
        q.status in {"confirmed", "corrected"}
        for q in exam.questions
    ) else "pending"
    db.commit()
    db.refresh(question)
    return question
