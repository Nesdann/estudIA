from app.db import SessionLocal
from app.models import Exam, ExamQuestion, QuestionRelation, StoredFile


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
    question_ids, exam_ids = create_frequency_fixture(subject["id"], [2023, 2024, 2025])

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")

    assert response.status_code == 200
    row = next(item for item in response.json() if item["canonical_question_id"] == question_ids[0])
    assert row["known_frequency"] == 3
    assert row["unknown_frequency"] == 0
    assert row["year_counts"] == [
        {"year": 2025, "count": 1},
        {"year": 2024, "count": 1},
        {"year": 2023, "count": 1},
    ]
    assert row["recency_weight"] == 6.0
    assert row["final_weight"] == 6.0


def test_unknown_year_is_separate(client, subject):
    create_frequency_fixture(subject["id"], [None, 2025])

    response = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")

    assert response.status_code == 200
    row = response.json()[0]
    assert row["known_frequency"] == 1
    assert row["unknown_frequency"] == 1


def test_occurrences_have_one_row_per_exam_and_canonical_group(client, subject):
    question_ids, exam_ids = create_frequency_fixture(subject["id"], [2023, 2024, 2025])

    client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    occurrences = client.get(f"/subjects/{subject['id']}/questions/occurrences").json()

    canonical = [row for row in occurrences if row["canonical_question_id"] == question_ids[0]]
    assert len(canonical) == 3
    assert {row["exam_id"] for row in canonical}.issubset(set(exam_ids))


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
