"""Frequency and recency calculation for confirmed question groups."""

from collections import defaultdict
from datetime import date
import json
import math

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import (
    BankSubtopic,
    BankTopic,
    Exam,
    ExamQuestion,
    KnowledgeAnswer,
    KnowledgeAnswerConcept,
    KnowledgeConcept,
    QuestionFrequency,
    QuestionOccurrence,
    QuestionRelation,
    Setting,
    Subject,
)


def _exam_recency_weight(exam_year: int, current_year: int) -> float:
    """Return a transparent age-based weight for an exam."""
    age = max(0, current_year - exam_year)
    if age <= 1:
        return 1.0
    if age == 2:
        return 0.85
    if age == 3:
        return 0.70
    if age == 4:
        return 0.60
    return 0.50


SCORE_WEIGHT_SETTING = "question_score_weights"
DEFAULT_SCORE_WEIGHTS = {
    "recency_weight": 15.0,
    "frequency_weight": 75.0,
    "coverage_weight": 10.0,
}


def get_question_score_weights(db: Session) -> tuple[dict[str, float], str]:
    setting = db.get(Setting, SCORE_WEIGHT_SETTING)
    if setting is None:
        return DEFAULT_SCORE_WEIGHTS.copy(), "default"

    try:
        stored = json.loads(setting.value)
        weights = {key: float(stored[key]) for key in DEFAULT_SCORE_WEIGHTS}
        valid = all(math.isfinite(value) and 0 <= value <= 100 for value in weights.values())
        valid = valid and math.isclose(sum(weights.values()), 100.0, abs_tol=0.001)
        if valid:
            return weights, "database"
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        pass
    return DEFAULT_SCORE_WEIGHTS.copy(), "default"


def save_question_score_weights(db: Session, weights: dict[str, float]) -> dict[str, float]:
    setting = db.get(Setting, SCORE_WEIGHT_SETTING)
    value = json.dumps(weights)
    if setting is None:
        db.add(Setting(key=SCORE_WEIGHT_SETTING, value=value))
    else:
        setting.value = value
    db.commit()
    _recalculate_existing_frequencies(db)
    return get_question_score_weights(db)[0]


def reset_question_score_weights(db: Session) -> dict[str, float]:
    db.execute(delete(Setting).where(Setting.key == SCORE_WEIGHT_SETTING))
    db.commit()
    _recalculate_existing_frequencies(db)
    return get_question_score_weights(db)[0]


def _recalculate_existing_frequencies(db: Session) -> None:
    """Keep persisted rankings in sync when global score weights change."""
    for subject_id in db.scalars(select(Subject.id)).all():
        calculate_question_frequency(db, subject_id)


def _component(value: float, weight: float, numerator: float, denominator: float) -> dict:
    normalized = min(1.0, max(0.0, value))
    return {
        "value": round(normalized, 6),
        "weight": weight,
        "points": round(100 * weight * normalized, 2),
        "numerator": round(numerator, 6),
        "denominator": round(denominator, 6),
    }


def calculate_question_frequency(db: Session, subject_id: int) -> list[QuestionFrequency]:
    configured_weights, _ = get_question_score_weights(db)
    score_weights = {
        "recency": configured_weights["recency_weight"] / 100,
        "frequency": configured_weights["frequency_weight"] / 100,
        "coverage": configured_weights["coverage_weight"] / 100,
    }
    exams = db.scalars(select(Exam).where(Exam.subject_id == subject_id)).all()
    exam_by_id = {exam.id: exam for exam in exams}
    available_years = {exam.year for exam in exams if exam.year is not None}
    recency_weight_by_exam = {
        exam.id: _exam_recency_weight(exam.year, date.today().year)
        for exam in exams
        if exam.year is not None
    }
    recency_denominator = sum(recency_weight_by_exam.values())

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

    all_relations = db.scalars(
        select(QuestionRelation).where(QuestionRelation.subject_id == subject_id)
    ).all()
    relations = [
        relation for relation in all_relations
        if relation.relationship == "equivalent" and relation.status == "confirmed"
    ]
    cannot_link = [
        (relation.source_question_id, relation.target_question_id)
        for relation in all_relations
        if relation.relationship == "different" and relation.status in {"confirmed", "rejected"}
    ]

    # Prevent an equivalence chain from overriding an explicit human/model decision
    # that two members of the resulting clusters are different.
    for relation in sorted(relations, key=lambda item: (-item.score, item.id)):
        first_root = find(relation.source_question_id)
        second_root = find(relation.target_question_id)
        if first_root == second_root:
            continue
        blocked = any(
            {find(first), find(second)} == {first_root, second_root}
            for first, second in cannot_link
        )
        if not blocked:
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

    occurrences: dict[int, dict[int, tuple[list[ExamQuestion], Exam]]] = defaultdict(dict)
    unknown_counts: dict[int, int] = defaultdict(int)

    for question in questions:
        canonical_id = canonical_by_question[question.id]
        exam = exam_by_id.get(question.exam_id)
        if exam is None:
            continue
        if exam.id not in occurrences[canonical_id]:
            occurrences[canonical_id][exam.id] = ([question], exam)
        else:
            occurrences[canonical_id][exam.id][0].append(question)

    topic_rows = db.execute(
        select(KnowledgeAnswer.question_id, BankTopic.name)
        .select_from(KnowledgeAnswerConcept)
        .join(KnowledgeAnswer, KnowledgeAnswerConcept.answer_id == KnowledgeAnswer.id)
        .join(KnowledgeConcept, KnowledgeAnswerConcept.concept_id == KnowledgeConcept.id)
        .join(BankSubtopic, KnowledgeConcept.subtopic_id == BankSubtopic.id)
        .join(BankTopic, BankSubtopic.topic_id == BankTopic.id)
        .where(
            KnowledgeAnswer.subject_id == subject_id,
            KnowledgeConcept.canonical_id.is_(None),
        )
    ).all()
    topic_names_by_question: dict[int, set[str]] = defaultdict(set)
    for question_id, topic_name in topic_rows:
        topic_names_by_question[question_id].add(topic_name)

    topic_totals_by_canonical: dict[int, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for canonical_id, exam_occurrences in occurrences.items():
        for exam_id, (exam_questions, exam) in exam_occurrences.items():
            question_ids = sorted(question.id for question in exam_questions)
            topic_names = sorted({
                topic_name
                for question in exam_questions
                for topic_name in topic_names_by_question.get(question.id, set())
            })
            share = 1.0 / len(topic_names) if topic_names else 0.0
            topic_weights = {name: share for name in topic_names}
            for name, weight in topic_weights.items():
                topic_totals_by_canonical[canonical_id][name] += weight
            db.add(QuestionOccurrence(
                subject_id=subject_id,
                canonical_question_id=canonical_id,
                question_id=question_ids[0],
                exam_id=exam_id,
                year=exam.year,
                evidence_question_ids=question_ids,
                topic_weights=topic_weights,
            ))

    for canonical_id, exam_occurrences in occurrences.items():
        year_counts: dict[int, int] = defaultdict(int)
        unknown = 0
        for _, (_, exam) in exam_occurrences.items():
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
        recency_weight = sum(
            recency_weight_by_exam.get(exam_id, 0.0)
            for exam_id, (_, exam) in exam_occurrences.items()
            if exam.year is not None
        )
        known_frequency = sum(year_counts.values())
        score_breakdown = {
            "recency": _component(
                recency_weight / recency_denominator if recency_denominator else 0.0,
                score_weights["recency"],
                recency_weight,
                recency_denominator,
            ),
            "frequency": _component(
                len(exam_occurrences) / len(exams) if exams else 0.0,
                score_weights["frequency"],
                len(exam_occurrences),
                len(exams),
            ),
            "coverage": _component(
                len(year_counts) / len(available_years) if available_years else 0.0,
                score_weights["coverage"],
                len(year_counts),
                len(available_years),
            ),
        }
        final_weight = round(sum(item["points"] for item in score_breakdown.values()), 2)

        db.add(QuestionFrequency(
            subject_id=subject_id,
            canonical_question_id=canonical_id,
            known_frequency=known_frequency,
            unknown_frequency=unknown_counts.get(canonical_id, 0),
            year_counts=ordered_counts,
            recency_weight=round(recency_weight, 6),
            final_weight=final_weight,
            score_breakdown=score_breakdown,
            topic_weights={
                name: round(weight, 4)
                for name, weight in topic_totals_by_canonical[canonical_id].items()
            },
        ))

    db.commit()
    return db.scalars(
        select(QuestionFrequency)
        .where(QuestionFrequency.subject_id == subject_id)
        .order_by(QuestionFrequency.final_weight.desc(), QuestionFrequency.known_frequency.desc(), QuestionFrequency.canonical_question_id)
    ).all()
