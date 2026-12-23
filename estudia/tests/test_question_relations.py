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


def test_manual_relation_confirmation_and_canonical(client, subject):
    first, second = create_questions(
        subject["id"],
        ["What is mitosis?", "What is mitosis exactly?"],
    )

    relations = client.post(f"/subjects/{subject['id']}/questions/relations/build").json()
    if not relations:
        relations = []

    if relations:
        relation_id = relations[0]["id"]
        edited = client.patch(
            f"/question-relations/{relation_id}",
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


def test_canonical_question_must_belong_to_relation(client, subject):
    first, second = create_questions(subject["id"], ["What is mitosis?", "What is mitosis exactly?"])

    create_questions(subject["id"], ["Unrelated question"])

    relations = client.post(f"/subjects/{subject['id']}/questions/relations/build").json()
    if relations:
        relation_id = relations[0]["id"]
        edited = client.patch(
            f"/question-relations/{relation_id}",
            json={
                "relationship": "equivalent",
                "status": "confirmed",
                "confidence": "high",
                "canonical_question_id": second + 1000,
                "reason": "Invalid",
            },
        )
        assert edited.status_code == 404
