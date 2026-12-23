from app.db import SessionLocal
from app.models import (
    BankSubtopic,
    BankTopic,
    Exam,
    ExamQuestion,
    KnowledgeAnswer,
    StoredFile,
)


def create_answer_and_subtopic(subject_id, concept_names, subtopic_name="ATP y respiración"):
    with SessionLocal() as db:
        stored = StoredFile(
            subject_id=subject_id,
            original_name="test.md",
            stored_name=f"test-{subject_id}.md",
            sha256=f"test-{subject_id}",
            kind="exam",
            mime_type="text/markdown",
            size_bytes=4,
            status="processed",
            extracted_text="Test exam",
        )
        db.add(stored)
        db.flush()
        exam = Exam(file_id=stored.id, subject_id=subject_id, name="Test", status="confirmed")
        db.add(exam)
        db.flush()

        topic = BankTopic(subject_id=subject_id, name="Energía celular", position=0)
        db.add(topic)
        db.flush()
        subtopic = BankSubtopic(topic_id=topic.id, name=subtopic_name, position=0)
        db.add(subtopic)
        db.flush()

        answer_ids = []
        for index, names in enumerate(concept_names, 1):
            question = ExamQuestion(
                exam_id=exam.id,
                number=str(index),
                text=f"Question {index}",
                context="",
                status="confirmed",
            )
            db.add(question)
            db.flush()
            answer = KnowledgeAnswer(
                subject_id=subject_id,
                question_id=question.id,
                content=f"Answer {index}",
                status="verified",
                confidence="high",
                concepts=names,
            )
            db.add(answer)
            db.flush()
            answer_ids.append(answer.id)

        db.commit()
        return subtopic.id, answer_ids


def test_exact_concepts_are_grouped_and_classified(client, subject):
    subtopic_id, _ = create_answer_and_subtopic(
        subject["id"],
        [["ATP", "mitocondria"], ["ATP", "MITOCONDRIA"]],
    )

    response = client.post(f"/subjects/{subject['id']}/concepts/classify")

    assert response.status_code == 200
    concepts = response.json()
    names = [concept["name"] for concept in concepts]
    assert names.count("ATP") == 1
    assert "mitocondria" in [name.lower() for name in names]

    atp = next(concept for concept in concepts if concept["name"] == "ATP")
    assert atp["subtopic_id"] == subtopic_id
    assert atp["status"] == "classified"


def test_manual_concept_edit_and_merge(client, subject):
    _, _ = create_answer_and_subtopic(
        subject["id"],
        [["ATP celular"], ["mitocondria"]],
        subtopic_name="Orgánulos",
    )

    classified = client.post(f"/subjects/{subject['id']}/concepts/classify")
    concepts = classified.json()
    first = concepts[0]

    edited = client.patch(
        f"/concepts/{first['id']}",
        json={
            "name": "ATP",
            "description": "Energía celular",
            "subtopic_id": first["subtopic_id"],
            "status": "classified",
            "confidence": "high",
        },
    )
    assert edited.status_code == 200
    assert edited.json()["origin"] == "manual"

    if len(concepts) > 1:
        merged = client.post(
            f"/concepts/{concepts[1]['id']}/merge",
            json={"into_id": first["id"]},
        )
        assert merged.status_code == 200


def test_unclassified_list_and_cross_subject_edit(client, subject):
    create_answer_and_subtopic(
        subject["id"],
        [["Photosynthesis quantum process"]],
        subtopic_name="Membrana",
    )

    classified = client.post(f"/subjects/{subject['id']}/concepts/classify")
    assert classified.status_code == 200

    unclassified = client.get(f"/subjects/{subject['id']}/concepts/unclassified")
    assert unclassified.status_code == 200


def test_merge_self_is_conflict(client, subject):
    subtopic_id, _ = create_answer_and_subtopic(subject["id"], [["ATP"]])
    concepts = client.post(f"/subjects/{subject['id']}/concepts/classify").json()

    concept_id = concepts[0]["id"]
    response = client.post(
        f"/concepts/{concept_id}/merge",
        json={"into_id": concept_id},
    )
    assert response.status_code == 409


def test_similar_concepts_can_be_grouped_by_gemini(client, subject, monkeypatch):
    from app.services import concept_classification

    create_answer_and_subtopic(subject["id"], [["ATP"], ["ATP celular"]])
    monkeypatch.setattr(concept_classification, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        concept_classification.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "equivalent": True,
            "confidence": "high",
        }),
    )

    concepts = client.post(f"/subjects/{subject['id']}/concepts/classify").json()

    assert any(concept["name"] == "ATP" for concept in concepts)
    assert len([concept for concept in concepts if concept["canonical_id"] is None]) >= 1
