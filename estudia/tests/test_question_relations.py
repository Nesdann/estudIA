import pytest

from app.db import SessionLocal
from app.models import (
    Exam,
    ExamQuestion,
    KnowledgeAnswer,
    StoredFile,
)


def create_questions(subject_id, texts):
    with SessionLocal() as db:
        stored = StoredFile(
            subject_id=subject_id,
            original_name="relations.md",
            stored_name=f"relations-{subject_id}.md",
            sha256=f"relations-{subject_id}-{len(texts)}",
            kind="exam",
            mime_type="text/markdown",
            size_bytes=20,
            status="processed",
            extracted_text="Test",
        )
        db.add(stored)
        db.flush()
        exam = Exam(file_id=stored.id, subject_id=subject_id, name="Test", status="confirmed")
        db.add(exam)
        db.flush()

        questions = []
        for index, text in enumerate(texts, 1):
            question = ExamQuestion(
                exam_id=exam.id,
                number=str(index),
                text=text,
                context="",
                status="confirmed",
                confidence="high",
            )
            db.add(question)
            db.flush()
            answer = KnowledgeAnswer(
                subject_id=subject_id,
                question_id=question.id,
                content=f"Answer about {text.lower()}",
                status="verified",
                confidence="high",
                concepts=["mitosis"],
            )
            db.add(answer)
            db.flush()
            questions.append(question)
        db.commit()
        return [question.id for question in questions]


def create_questions_across_years(subject_id, texts, years):
    with SessionLocal() as db:
        questions = []
        for index, (text, year) in enumerate(zip(texts, years), 1):
            stored = StoredFile(
                subject_id=subject_id,
                original_name=f"exam-{year}-{index}.md",
                stored_name=f"near-duplicate-{subject_id}-{index}",
                sha256=f"near-duplicate-{subject_id}-{index}",
                kind="exam",
                mime_type="text/markdown",
                size_bytes=20,
                status="processed",
                extracted_text="Exam",
            )
            db.add(stored)
            db.flush()
            exam = Exam(file_id=stored.id, subject_id=subject_id, year=year, status="confirmed")
            db.add(exam)
            db.flush()
            question = ExamQuestion(
                exam_id=exam.id,
                number="1",
                text=text,
                context="",
                status="confirmed",
                confidence="high",
            )
            db.add(question)
            db.flush()
            questions.append(question)
        db.commit()
        return [question.id for question in questions]


def test_exact_normalized_questions_are_equivalent(client, subject):
    first, second = create_questions(
        subject["id"],
        ["¿Qué es la mitosis?", "Que es la mitosis"],
    )

    response = client.post(f"/subjects/{subject['id']}/questions/relations/build")

    assert response.status_code == 200
    exact = [r for r in response.json() if r["method"] == "exact"]
    assert len(exact) == 1
    assert exact[0]["relationship"] == "equivalent"
    assert exact[0]["status"] == "confirmed"
    assert exact[0]["score"] == 100
    assert exact[0]["canonical_question_id"] == first


def test_low_similarity_is_not_created_as_candidate(client, subject):
    create_questions(subject["id"], ["Lisosomal enzymes", "Ocean currents"])

    response = client.post(f"/subjects/{subject['id']}/questions/relations/build")

    assert response.status_code == 200
    assert response.json() == []


def test_gemini_equivalence_candidate_is_pending_at_medium_confidence(client, subject, monkeypatch):
    from app.services import question_relations

    first, second = create_questions(
        subject["id"],
        ["Define mitosis", "Explain the process of mitosis"],
    )
    monkeypatch.setattr(question_relations, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        question_relations.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "relationship": "equivalent",
            "confidence": "medium",
            "canonical_question": "Define mitosis",
            "reason": "Both require the same basic definition.",
        }),
    )
    monkeypatch.setattr(question_relations, "local_score", lambda db, source, target: 85)

    response = client.post(f"/subjects/{subject['id']}/questions/relations/build")

    assert response.status_code == 200
    candidate = next(r for r in response.json() if r["relationship"] == "equivalent")
    assert candidate["method"] == "gemini"
    assert candidate["status"] == "pending"
    assert candidate["confidence"] == "medium"


def test_borderline_text_overlap_uses_gemini_and_saves_year_evidence(client, subject, monkeypatch):
    from app.services import question_relations

    create_questions_across_years(
        subject["id"],
        ["Define mitosis", "What is the definition of mitosis?"],
        [2022, 2025],
    )
    calls = []
    monkeypatch.setattr(question_relations, "get_api_key", lambda db: "fake-key")

    def classify(key, prompt, cls):
        calls.append(prompt)
        assert "2022" in prompt and "2025" in prompt
        assert "shared terms" in prompt
        return cls.model_validate({
            "relationship": "equivalent",
            "confidence": "high",
            "canonical_question": "Define mitosis",
            "reason": "Both request a definition of mitosis.",
        })

    monkeypatch.setattr(question_relations.gemini, "generate_json", classify)
    response = client.post(f"/subjects/{subject['id']}/questions/relations/build")

    assert response.status_code == 200
    assert len(calls) == 1
    relation = response.json()[0]
    assert relation["status"] == "confirmed"
    assert relation["method"] == "gemini"
    assert "Solapamiento textual" in relation["reason"]
    assert "2022" in relation["reason"] and "2025" in relation["reason"]


def test_frequency_ranking_groups_exact_repeats_after_relation_scan(client, subject):
    create_questions_across_years(
        subject["id"],
        ["¿Qué es la calidad de software?", "Que es la calidad de software", "¿Qué es la calidad de software?"],
        [2022, 2023, 2024],
    )

    before = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    assert before.status_code == 200
    assert len(before.json()) == 3
    assert {row["known_frequency"] for row in before.json()} == {1}

    scanned = client.post(f"/subjects/{subject['id']}/questions/relations/build")
    assert scanned.status_code == 200
    assert len([item for item in scanned.json() if item["status"] == "confirmed"]) == 3

    after = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    assert after.status_code == 200
    assert len(after.json()) == 1
    assert after.json()[0]["known_frequency"] == 3
    assert after.json()[0]["final_weight"] == 100


def test_negation_difference_is_reviewed_and_never_automatically_grouped(client, subject, monkeypatch):
    from app.services import question_relations
    from app.models import QuestionFrequency
    from sqlalchemy import select

    create_questions_across_years(
        subject["id"],
        [
            "Explain why mitosis does not occur during interphase",
            "Explain why mitosis occurs during interphase",
        ],
        [2021, 2025],
    )
    monkeypatch.setattr(question_relations, "get_api_key", lambda db: "fake-key")

    def classify(key, prompt, cls):
        assert "does not occur" in prompt
        assert "negación" in prompt
        return cls.model_validate({
            "relationship": "different",
            "confidence": "high",
            "canonical_question": "",
            "reason": "La negación cambia la afirmación que debe evaluarse.",
        })

    monkeypatch.setattr(question_relations.gemini, "generate_json", classify)
    response = client.post(f"/subjects/{subject['id']}/questions/relations/build")
    relation = response.json()[0]
    assert relation["relationship"] == "different"
    assert relation["status"] == "pending"
    assert relation["canonical_question_id"] is None

    client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    with SessionLocal() as db:
        groups = db.scalars(
            select(QuestionFrequency).where(QuestionFrequency.subject_id == subject["id"])
        ).all()
    assert len(groups) == 2


def test_borderline_candidate_is_not_sent_to_gemini_twice(client, subject, monkeypatch):
    from app.services import question_relations

    create_questions_across_years(
        subject["id"], ["Define mitosis", "What is the definition of mitosis?"], [2022, 2025]
    )
    calls = 0
    monkeypatch.setattr(question_relations, "get_api_key", lambda db: "fake-key")

    def classify(key, prompt, cls):
        nonlocal calls
        calls += 1
        return cls.model_validate({
            "relationship": "equivalent", "confidence": "medium",
            "canonical_question": "", "reason": "Revisión ambigua.",
        })

    monkeypatch.setattr(question_relations.gemini, "generate_json", classify)
    first = client.post(f"/subjects/{subject['id']}/questions/relations/build")
    second = client.post(f"/subjects/{subject['id']}/questions/relations/build")

    assert first.status_code == second.status_code == 200
    assert calls == 1
    assert len(second.json()) == 1


def test_near_identical_reordered_text_waits_for_review_without_gemini(client, subject, monkeypatch):
    from app.services import question_relations

    create_questions_across_years(
        subject["id"],
        ["Explain mitosis carefully", "Mitosis carefully explain"],
        [2020, 2025],
    )
    monkeypatch.setattr(question_relations, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        question_relations.gemini,
        "generate_json",
        lambda *args: pytest.fail("Gemini should not be called for high lexical overlap"),
    )

    response = client.post(f"/subjects/{subject['id']}/questions/relations/build")
    candidate = response.json()[0]
    assert candidate["status"] == "pending"
    assert candidate["method"] == "local"
    assert "se evita auto-unir" in candidate["reason"]


def test_manual_relation_confirmation_and_canonical(client, subject):
    first, second = create_questions(
        subject["id"],
        ["What is mitosis?", "What is mitosis exactly?"],
    )

    relations = client.post(f"/subjects/{subject['id']}/questions/relations/build").json()
    assert relations, "The similar wording should create a reviewable candidate."

    edited = client.patch(
        f"/question-relations/{relations[0]['id']}",
        json={
            "relationship": "equivalent",
            "status": "confirmed",
            "confidence": "high",
            "canonical_question_id": first,
            "reason": "Confirmed manually",
        },
    )
    assert edited.status_code == 200
    assert edited.json()["method"] == "manual"
    assert edited.json()["canonical_question_id"] == first

    calculated = client.post(f"/subjects/{subject['id']}/questions/frequency/calculate")
    assert calculated.status_code == 200
    assert len(calculated.json()) == 1


def test_canonical_question_must_belong_to_relation(client, subject):
    first, second = create_questions(subject["id"], ["What is mitosis?", "What is mitosis exactly?"])

    create_questions(subject["id"], ["Unrelated question"])

    relations = client.post(f"/subjects/{subject['id']}/questions/relations/build").json()
    assert relations, "A high-overlap pair should be presented for review."
    edited = client.patch(
        f"/question-relations/{relations[0]['id']}",
        json={
            "relationship": "equivalent",
            "status": "confirmed",
            "confidence": "high",
            "canonical_question_id": second + 1000,
            "reason": "Invalid",
        },
    )
    assert edited.status_code == 404
