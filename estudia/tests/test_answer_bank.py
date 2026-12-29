from app.services import answer_bank


def create_exam_and_piece(client, subject, monkeypatch):
    from app.services import exam_extraction

    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": "Partial",
            "year": 2025,
            "questions": [{
                "number": "1",
                "text": "Where is ATP produced?",
                "context": "",
                "confidence": "high",
            }],
        }),
    )

    client.post(
        f"/subjects/{subject['id']}/files",
        params={"kind": "exam"},
        files=[("files", ("exam.md", b"1. Where is ATP produced?", "text/markdown"))],
    )

    bank_material = client.post(
        f"/subjects/{subject['id']}/files",
        params={"kind": "material"},
        files=[("files", ("material.md", b"# Energy\n\n## Mitochondria\nATP is produced in mitochondria.", "text/markdown"))],
    )
    assert bank_material.status_code == 201

    build = client.post(f"/subjects/{subject['id']}/bank/build")
    assert build.status_code == 202

    question = client.get(f"/subjects/{subject['id']}/exams").json()[0]["questions"][0]
    return question


def test_generate_answer_from_evidence(client, subject, monkeypatch):
    question = create_exam_and_piece(client, subject, monkeypatch)

    from app.services.bank_search import PieceHit
    monkeypatch.setattr(
        answer_bank,
        "search_pieces",
        lambda db, subject_id, query, limit=5, subtopic_id=None: [
            PieceHit(
                piece_id=1,
                score=-1,
                snippet="ATP is produced in mitochondria",
                heading_path="Mitochondria",
                topic_name="Energy",
                subtopic_name="Mitochondria",
                file_name="material.md",
            )
        ],
    )
    monkeypatch.setattr(answer_bank, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        answer_bank.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "status": "verified",
            "answer": "ATP is produced in mitochondria.",
            "concepts": ["ATP", "mitochondria"],
            "evidence": [{
                "piece_id": 1,
                "excerpt": "ATP is produced in mitochondria.",
            }],
            "confidence": "high",
        }),
    )

    response = client.post(f"/questions/{question['id']}/answer")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "verified"
    assert body["content"] == "ATP is produced in mitochondria."
    assert body["concepts"] == ["ATP", "mitochondria"]
    assert body["evidence"][0]["piece_id"] == 1


def test_answer_batch_retry_skips_items_already_completed(client, subject, monkeypatch):
    create_exam_and_piece(client, subject, monkeypatch)
    from app.services.bank_search import PieceHit

    monkeypatch.setattr(answer_bank, "search_pieces", lambda *a, **k: [
        PieceHit(1, -1, "ATP is produced in mitochondria", "Mitochondria", "Energy", "Mitochondria", "material.md")
    ])
    monkeypatch.setattr(answer_bank, "get_api_key", lambda db: "fake-key")
    calls = 0

    def generate(key, prompt, model_cls):
        nonlocal calls
        calls += 1
        return model_cls.model_validate({
            "status": "verified",
            "answer": "ATP is produced in mitochondria.",
            "concepts": ["ATP"],
            "evidence": [{"piece_id": 1, "excerpt": "ATP is produced in mitochondria."}],
            "confidence": "high",
        })

    monkeypatch.setattr(answer_bank.gemini, "generate_json", generate)
    for _ in range(2):
        result = client.post(f"/subjects/{subject['id']}/answers/build")
        assert result.status_code == 202
    assert calls == 1


def test_answer_missing_without_api_key(client, subject, monkeypatch):
    question = create_exam_and_piece(client, subject, monkeypatch)
    monkeypatch.setattr(answer_bank, "get_api_key", lambda db: None)

    response = client.post(f"/questions/{question['id']}/answer")

    assert response.status_code == 200
    assert response.json()["status"] == "missing"


def test_answer_rejects_evidence_from_unknown_piece(client, subject, monkeypatch):
    question = create_exam_and_piece(client, subject, monkeypatch)

    from app.services.bank_search import PieceHit
    monkeypatch.setattr(answer_bank, "search_pieces", lambda *a, **k: [
        PieceHit(1, -1, "ATP", "Mitochondria", "Energy", "Mitochondria", "material.md")
    ])
    monkeypatch.setattr(answer_bank, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        answer_bank.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "status": "verified",
            "answer": "ATP is produced in mitochondria.",
            "concepts": ["ATP"],
            "evidence": [{"piece_id": 999, "excerpt": "invented evidence"}],
            "confidence": "high",
        }),
    )

    answer = client.post(f"/questions/{question['id']}/answer").json()
    assert all(evidence["excerpt"] != "invented evidence" for evidence in answer["evidence"])


def test_answer_rejects_excerpt_not_found_in_piece(client, subject, monkeypatch):
    question = create_exam_and_piece(client, subject, monkeypatch)

    from app.services.bank_search import PieceHit
    monkeypatch.setattr(answer_bank, "search_pieces", lambda *a, **k: [
        PieceHit(1, -1, "ATP", "Mitochondria", "Energy", "Mitochondria", "material.md")
    ])
    monkeypatch.setattr(answer_bank, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        answer_bank.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "status": "verified",
            "answer": "ATP is produced in mitochondria.",
            "concepts": ["ATP"],
            "evidence": [{"piece_id": 1, "excerpt": "fabricated statement"}],
            "confidence": "high",
        }),
    )

    answer = client.post(f"/questions/{question['id']}/answer").json()
    assert all(evidence["excerpt"] != "fabricated statement" for evidence in answer["evidence"])


def test_manual_answer_edit(client, subject, monkeypatch):
    question = create_exam_and_piece(client, subject, monkeypatch)

    from app.services.bank_search import PieceHit
    monkeypatch.setattr(answer_bank, "search_pieces", lambda *a, **k: [])
    answer = client.post(f"/questions/{question['id']}/answer").json()

    edited = client.patch(
        f"/answers/{answer['id']}",
        json={
            "content": "Corrected answer",
            "status": "verified",
            "confidence": "high",
            "concepts": ["Mitochondria", "ATP"],
        },
    )

    assert edited.status_code == 200
    assert edited.json()["origin"] == "manual"
    assert edited.json()["content"] == "Corrected answer"
