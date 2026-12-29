from datetime import date

import pytest

from app.db import SessionLocal, engine, init_db
from app.models import (
    BankSubtopic,
    BankTopic,
    Exam,
    ExamQuestion,
    KnowledgeAnswer,
    KnowledgeAnswerConcept,
    KnowledgeConcept,
    QuestionRelation,
    StoredFile,
)
from app.services.question_frequency import _exam_recency_weight


def create_frequency_fixture(subject_id, years, duplicate_in_latest=True):
    with SessionLocal() as db:
        questions = []
        exams = []
        for index, year in enumerate(years, 1):
            stored = StoredFile(
                subject_id=subject_id,
                original_name=f"exam-{year}-{index}.md",
                stored_name=f"exam-{year}-{index}.md",
                sha256=f"frequency-{subject_id}-{year}-{index}",
                kind="exam",
                mime_type="text/markdown",
                size_bytes=10,
                status="processed",
                extracted_text="Test",
            )
            db.add(stored)
            db.flush()
            exam = Exam(file_id=stored.id, subject_id=subject_id, name="Exam", year=year, status="confirmed")
            db.add(exam)
            db.flush()
            exams.append(exam)

            question = ExamQuestion(
                exam_id=exam.id,
                number="1",
                text="¿Qué es la mitosis?" if index == 1 else "Defina mitosis",
                context="",
                status="confirmed",
                confidence="high",
            )
            db.add(question)
            db.flush()
            questions.append(question)

            known_years = [known for known in years if known is not None]
            if duplicate_in_latest and known_years and year == max(known_years):
                duplicate = ExamQuestion(
                    exam_id=exam.id,
                    number="2",
                    text="Explique la mitosis",
                    context="",
                    status="confirmed",
                    confidence="high",
                )
                db.add(duplicate)
                db.flush()
                questions.append(duplicate)

        for target in questions[1:]:
            db.add(QuestionRelation(
                subject_id=subject_id,
                source_question_id=questions[0].id,
                target_question_id=target.id,
                relationship="equivalent",
                status="confirmed",
                confidence="high",
                method="exact",
                score=100,
                canonical_question_id=questions[0].id,
            ))

        db.commit()
        return [question.id for question in questions], [exam.id for exam in exams]


def test_frequency_counts_years_not_duplicate_questions(client, subject):
    current_year = date.today().year
    years = [current_year - 2, current_year - 1, current_year]
    question_ids, exam_ids = create_frequency_fixture(subject["id"], years)

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")

    assert response.status_code == 200
    row = next(item for item in response.json() if item["canonical_question_id"] == question_ids[0])
    assert row["known_frequency"] == 3
    assert row["unknown_frequency"] == 0
    assert row["year_counts"] == [{"year": year, "count": 1} for year in reversed(years)]
    assert row["recency_weight"] == pytest.approx(2.85, abs=1e-6)
    assert row["final_weight"] == 100.0
    assert row["score_breakdown"]["recency"]["value"] == 1.0
    assert row["score_breakdown"]["recency"]["points"] == 15.0
    assert row["score_breakdown"]["frequency"]["numerator"] == 3
    assert row["score_breakdown"]["frequency"]["denominator"] == 3
    assert row["score_breakdown"]["frequency"]["points"] == 75.0
    assert row["score_breakdown"]["coverage"]["numerator"] == 3
    assert row["score_breakdown"]["coverage"]["denominator"] == 3
    assert row["score_breakdown"]["coverage"]["points"] == 10.0


@pytest.mark.parametrize(
    ("age", "expected"),
    [(0, 1.0), (1, 1.0), (2, 0.85), (3, 0.70), (4, 0.60), (5, 0.50), (20, 0.50)],
)
def test_recency_weight_uses_requested_age_schedule(age, expected):
    assert _exam_recency_weight(date.today().year - age, date.today().year) == expected


def test_frequency_weight_makes_repeated_question_rank_above_single_occurrence(client, subject):
    current_year = date.today().year
    question_ids, _ = create_frequency_fixture(
        subject["id"], [current_year - 2, current_year - 1, current_year], duplicate_in_latest=False
    )
    with SessionLocal() as db:
        db.query(QuestionRelation).delete()
        db.add(QuestionRelation(
            subject_id=subject["id"],
            source_question_id=question_ids[0],
            target_question_id=question_ids[2],
            relationship="equivalent",
            status="confirmed",
            confidence="high",
            method="manual",
            score=100,
            canonical_question_id=question_ids[0],
        ))
        db.commit()

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    rows = {item["canonical_question_id"]: item for item in response.json()}

    assert rows[question_ids[0]]["known_frequency"] == 2
    assert rows[question_ids[0]]["final_weight"] > rows[question_ids[1]]["final_weight"]


def test_unknown_year_is_separate(client, subject):
    create_frequency_fixture(subject["id"], [None, 2025])

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")

    assert response.status_code == 200
    row = response.json()[0]
    assert row["known_frequency"] == 1
    assert row["unknown_frequency"] == 1
    assert row["score_breakdown"]["frequency"]["numerator"] == 2
    assert row["score_breakdown"]["frequency"]["denominator"] == 2
    assert row["score_breakdown"]["recency"]["denominator"] == 1
    assert row["score_breakdown"]["coverage"]["denominator"] == 1


def test_occurrences_have_one_row_per_exam_and_canonical_group(client, subject):
    question_ids, exam_ids = create_frequency_fixture(subject["id"], [2023, 2024, 2025])

    client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    occurrences = client.get(f"/subjects/{subject['id']}/questions/occurrences").json()

    canonical = [row for row in occurrences if row["canonical_question_id"] == question_ids[0]]
    assert len(canonical) == 3
    assert {row["exam_id"] for row in canonical}.issubset(set(exam_ids))
    latest = next(row for row in canonical if row["year"] == 2025)
    assert {item["question_id"] for item in latest["evidence"]} == set(question_ids[2:])


def test_pending_relation_does_not_add_frequency(client, subject):
    question_ids, exam_ids = create_frequency_fixture(subject["id"], [2024, 2025])

    with SessionLocal() as db:
        relations = db.query(QuestionRelation).all()
        for relation in relations:
            relation.status = "pending"
        db.commit()

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")

    assert response.status_code == 200
    assert all(row["known_frequency"] <= 1 for row in response.json())


def test_explicit_different_decision_blocks_transitive_equivalence_chain(client, subject):
    question_ids, _ = create_frequency_fixture(subject["id"], [2022, 2023], duplicate_in_latest=True)
    first, second, third = question_ids[:3]
    with SessionLocal() as db:
        db.add(QuestionRelation(
            subject_id=subject["id"],
            source_question_id=first,
            target_question_id=third,
            relationship="different",
            status="rejected",
            confidence="high",
            method="manual",
            score=100,
            reason="A reviewer marked these as different.",
        ))
        db.commit()

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    groups = {item["canonical_question_id"] for item in response.json()}
    assert first in groups
    assert third in groups
    assert len(groups) == 2


def test_existing_database_migrates_topic_and_evidence_columns(client):
    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE question_occurrence DROP COLUMN topic_weights")
        connection.exec_driver_sql("ALTER TABLE question_occurrence DROP COLUMN evidence_question_ids")
        connection.exec_driver_sql("ALTER TABLE question_frequency DROP COLUMN topic_weights")
        connection.exec_driver_sql("ALTER TABLE question_frequency DROP COLUMN score_breakdown")

    init_db()

    with engine.connect() as connection:
        occurrence_columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(question_occurrence)")
        }
        frequency_columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(question_frequency)")
        }
    assert {"topic_weights", "evidence_question_ids"}.issubset(occurrence_columns)
    assert {"topic_weights", "score_breakdown"}.issubset(frequency_columns)


def test_score_uses_actual_year_gaps_and_frequency_weight(client, subject):
    current_year = date.today().year
    question_ids, _ = create_frequency_fixture(
        subject["id"], [current_year - 7, current_year - 4, current_year - 1], duplicate_in_latest=False
    )
    with SessionLocal() as db:
        db.query(QuestionRelation).delete()
        db.add(QuestionRelation(
            subject_id=subject["id"],
            source_question_id=question_ids[0],
            target_question_id=question_ids[2],
            relationship="equivalent",
            status="confirmed",
            confidence="high",
            method="manual",
            score=100,
            canonical_question_id=question_ids[0],
        ))
        db.commit()

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    row = next(item for item in response.json() if item["canonical_question_id"] == question_ids[0])

    assert row["score_breakdown"]["recency"]["numerator"] == 1.5
    assert row["score_breakdown"]["recency"]["denominator"] == 2.1
    assert row["score_breakdown"]["recency"]["value"] == round(1.5 / 2.1, 6)
    assert row["score_breakdown"]["frequency"]["value"] == pytest.approx(2 / 3)
    assert row["score_breakdown"]["coverage"]["value"] == pytest.approx(2 / 3)
    assert row["final_weight"] == 67.38


def test_frequency_score_uses_weights_saved_in_settings(client, subject):
    current_year = date.today().year
    question_ids, _ = create_frequency_fixture(
        subject["id"], [current_year - 7, current_year - 4, current_year - 1], duplicate_in_latest=False
    )
    with SessionLocal() as db:
        db.query(QuestionRelation).delete()
        db.add(QuestionRelation(
            subject_id=subject["id"],
            source_question_id=question_ids[0],
            target_question_id=question_ids[2],
            relationship="equivalent",
            status="confirmed",
            confidence="high",
            method="manual",
            score=100,
            canonical_question_id=question_ids[0],
        ))
        db.commit()

    configured = client.put(
        "/settings/question-score",
        json={"recency_weight": 20, "frequency_weight": 60, "coverage_weight": 20},
    )
    assert configured.status_code == 200
    updated_rows = client.get(f"/subjects/{subject['id']}/questions/frequency").json()
    updated_row = next(item for item in updated_rows if item["canonical_question_id"] == question_ids[0])
    assert updated_row["final_weight"] == 67.62
    assert updated_row["score_breakdown"]["frequency"]["weight"] == 0.6

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    row = next(item for item in response.json() if item["canonical_question_id"] == question_ids[0])

    assert row["score_breakdown"]["recency"]["weight"] == 0.2
    assert row["score_breakdown"]["frequency"]["weight"] == 0.6
    assert row["score_breakdown"]["coverage"]["weight"] == 0.2
    assert row["final_weight"] == 67.62


def test_unknown_year_only_group_has_safe_zero_recency_and_coverage(client, subject):
    question_ids, _ = create_frequency_fixture(
        subject["id"], [None], duplicate_in_latest=False
    )

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    row = response.json()[0]

    assert row["final_weight"] == 75.0
    assert row["score_breakdown"]["recency"]["value"] == 0
    assert row["score_breakdown"]["coverage"]["value"] == 0
    assert row["score_breakdown"]["frequency"]["value"] == 1
    assert row["topic_weights"] == {}


def test_frequency_splits_each_exam_occurrence_across_classified_topics_and_returns_evidence(client, subject):
    question_ids, exam_ids = create_frequency_fixture(
        subject["id"], [2023, 2025], duplicate_in_latest=False
    )
    with SessionLocal() as db:
        topics = []
        for name in ("Biología", "Genética"):
            topic = BankTopic(subject_id=subject["id"], name=name, position=len(topics), origin="auto")
            db.add(topic)
            db.flush()
            subtopic = BankSubtopic(topic_id=topic.id, name=f"{name} celular", position=0, origin="auto")
            db.add(subtopic)
            db.flush()
            concept = KnowledgeConcept(
                subject_id=subject["id"],
                name=f"concepto {name}",
                subtopic_id=subtopic.id,
                status="classified",
                confidence="high",
            )
            db.add(concept)
            db.flush()
            topics.append((topic.name, concept.id))

        for question_id, selected_topics in (
            (question_ids[0], topics),
            (question_ids[1], topics[:1]),
        ):
            answer = KnowledgeAnswer(
                subject_id=subject["id"],
                question_id=question_id,
                status="verified",
                confidence="high",
                concepts=[],
            )
            db.add(answer)
            db.flush()
            for _, concept_id in selected_topics:
                db.add(KnowledgeAnswerConcept(answer_id=answer.id, concept_id=concept_id))
        db.commit()

    calculated = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    assert calculated.status_code == 200
    row = next(item for item in calculated.json() if item["canonical_question_id"] == question_ids[0])
    assert row["topic_weights"] == {"Biología": 1.5, "Genética": 0.5}

    occurrences = client.get(f"/subjects/{subject['id']}/questions/occurrences").json()
    grouped = [item for item in occurrences if item["canonical_question_id"] == question_ids[0]]
    assert len(grouped) == 2
    first = next(item for item in grouped if item["year"] == 2023)
    assert first["topic_weights"] == {"Biología": 0.5, "Genética": 0.5}
    assert first["exam_name"] == "Exam"
    assert first["evidence"][0]["text"] == "¿Qué es la mitosis?"
    assert first["evidence"][0]["match_method"] == "canonical"
    second = next(item for item in grouped if item["year"] == 2025)
    assert second["evidence"][0]["match_method"] == "exact"
    assert "Coincidencia exacta" in second["evidence"][0]["match_reason"]
