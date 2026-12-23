"""Frequency and recency calculation for confirmed question groups."""

from collections import defaultdict

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import (
    Exam,
    ExamQuestion,
    QuestionFrequency,
    QuestionOccurrence,
    QuestionRelation,
)


def _weights_for(years: list[int]) -> tuple[float, list[dict]]:
    ordered = sorted(set(years), reverse=True)
    weights = settings.recency_weights or [3.0, 2.0, 1.0, 0.5]
    breakdown: list[dict] = []
    total = 0.0
    for index, year in enumerate(ordered):
        weight = weights[index] if index < len(weights) else weights[-1]
        breakdown.append({"year": year, "weight": weight})
        total += weight
    return total, breakdown


def calculate_question_frequency(db: Session, subject_id: int) -> list[QuestionFrequency]:
    questions = db.scalars(
        select(ExamQuestion).join(ExamQuestion.exam).where(
            ExamQuestion.exam.has(subject_id=subject_id)
        ).order_by(ExamQuestion.id)
    ).all()

    parent = {question.id: question.id for question in questions}

    def find(value: int) -> int:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(first: int, second: int) -> None:
        root_first = find(first)
        root_second = find(second)
        if root_first != root_second:
            parent[root_second] = root_first

    relations = db.scalars(
        select(QuestionRelation).where(
            QuestionRelation.subject_id == subject_id,
            QuestionRelation.relationship == "equivalent",
            QuestionRelation.status == "confirmed",
        )
    ).all()

    for relation in relations:
        union(relation.source_question_id, relation.target_question_id)

    components: dict[int, list[ExamQuestion]] = {}
    for question in questions:
        components.setdefault(find(question.id), []).append(question)

    canonical_by_question: dict[int, int] = {}
    canonical_options: dict[int, int] = {}

    for relation in relations:
        if relation.canonical_question_id:
            for question_id in {relation.source_question_id, relation.target_question_id}:
                root = find(question_id)
                canonical_options[root] = relation.canonical_question_id

    for root, component in components.items():
        canonical_id = canonical_options.get(root)
        if canonical_id not in {question.id for question in component}:
            canonical_id = min(question.id for question in component)
        for question in component:
            canonical_by_question[question.id] = canonical_id

    db.execute(delete(QuestionOccurrence).where(QuestionOccurrence.subject_id == subject_id))
    db.execute(delete(QuestionFrequency).where(QuestionFrequency.subject_id == subject_id))

    exam_by_question: dict[int, Exam] = {}
    for question in questions:
        exam = db.get(Exam, question.exam_id)
        if exam:
            exam_by_question[question.id] = exam

    occurrences: dict[int, dict[int, tuple[ExamQuestion, Exam]]] = defaultdict(dict)
    unknown_counts: dict[int, int] = defaultdict(int)

    for question in questions:
        canonical_id = canonical_by_question[question.id]
        exam = exam_by_question.get(question.id)
        if exam is None:
            continue
        if exam.id not in occurrences[canonical_id]:
            occurrences[canonical_id][exam.id] = (question, exam)

    for canonical_id, exam_occurrences in occurrences.items():
        for exam_id, (question, exam) in exam_occurrences.items():
            db.add(QuestionOccurrence(
                subject_id=subject_id,
                canonical_question_id=canonical_id,
                question_id=question.id,
                exam_id=exam_id,
                year=exam.year,
            ))

    for canonical_id, exam_occurrences in occurrences.items():
        year_counts: dict[int, int] = defaultdict(int)
        unknown = 0
        for _, (question, exam) in exam_occurrences.items():
            if exam.year is None:
                unknown += 1
            else:
                year_counts[exam.year] += 1

        if unknown:
            unknown_counts[canonical_id] = unknown

        ordered_counts = [
            {"year": year, "count": count}
            for year, count in sorted(year_counts.items(), reverse=True)
        ]
        recency_weight, breakdown = _weights_for(list(year_counts.keys()))
        known_frequency = sum(year_counts.values())
        final_weight = recency_weight

        db.add(QuestionFrequency(
            subject_id=subject_id,
            canonical_question_id=canonical_id,
            known_frequency=known_frequency,
            unknown_frequency=unknown_counts.get(canonical_id, 0),
            year_counts=ordered_counts,
            recency_weight=recency_weight,
            final_weight=final_weight,
        ))

    db.commit()
    return db.scalars(
        select(QuestionFrequency)
        .where(QuestionFrequency.subject_id == subject_id)
        .order_by(QuestionFrequency.final_weight.desc(), QuestionFrequency.known_frequency.desc(), QuestionFrequency.canonical_question_id)
    ).all()
