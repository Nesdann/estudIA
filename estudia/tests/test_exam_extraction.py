from app.services import exam_extraction


def upload_exam(client, subject, content=b"# Partial\n1A. Explain mitosis"):
    response = client.post(
        f"/subjects/{subject['id']}/files",
        params={"kind": "exam"},
        files=[("files", ("exam.md", content, "text/markdown"))],
    )
    assert response.status_code == 201
    return response.json()["accepted"][0]


def test_exam_is_extracted_automatically(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")

    def fake_json(key, prompt, cls):
        return cls.model_validate({
            "name": "Primer parcial",
            "year": 2025,
            "questions": [{
                "number": "1A",
                "text": "Explain mitosis",
                "context": "About cell division",
                "confidence": "high",
            }],
        })

    monkeypatch.setattr(exam_extraction.gemini, "generate_json", fake_json)

    uploaded = upload_exam(client, subject)
    detail = client.get(f"/files/{uploaded['id']}").json()
    exams = client.get(f"/subjects/{subject['id']}/exams").json()

    assert detail["status"] == "processed"
    assert len(exams) == 1
    assert exams[0]["name"] == "Primer parcial"
    assert exams[0]["year"] == 2025
    assert exams[0]["questions"][0]["text"] == "Explain mitosis"
    assert exams[0]["questions"][0]["context"] == "About cell division"


def test_missing_api_key_creates_retryable_exam(client, subject):
    uploaded = upload_exam(client, subject)
    detail = client.get(f"/files/{uploaded['id']}").json()
    exams = client.get(f"/subjects/{subject['id']}/exams").json()

    assert detail["status"] == "processed"
    assert len(exams) == 1
    assert exams[0]["status"] == "pending"
    assert "API key" in exams[0]["error"]


def test_exam_metadata_and_question_can_be_edited(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": None,
            "questions": [{
                "number": "2",
                "text": "Original question",
                "context": "",
                "confidence": "low",
            }],
        }),
    )

    upload_exam(client, subject)
    exam = client.get(f"/subjects/{subject['id']}/exams").json()[0]

    updated_exam = client.patch(
        f"/exams/{exam['id']}",
        json={"name": "Second partial", "year": 2024},
    )
    assert updated_exam.status_code == 200
    assert updated_exam.json()["name"] == "Second partial"
    assert updated_exam.json()["year"] == 2024

    question_id = exam["questions"][0]["id"]
    updated_question = client.patch(
        f"/exam-questions/{question_id}",
        json={
            "number": "2A",
            "text": "Corrected question",
            "context": "Shared context",
            "status": "corrected",
        },
    )
    assert updated_question.status_code == 200
    assert updated_question.json()["text"] == "Corrected question"

    confirmed = client.post(f"/exams/{exam['id']}/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"


def test_extraction_requires_processed_exam(client, subject):
    material = client.post(
        f"/subjects/{subject['id']}/files",
        params={"kind": "material"},
        files=[("files", ("notes.md", b"Notes", "text/markdown"))],
    )
    file_id = material.json()["accepted"][0]["id"]

    response = client.post(f"/files/{file_id}/extract-exam")
    assert response.status_code == 422


def test_extraction_prompt_requests_subquestions_context_and_explicit_year(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    seen = {}

    def fake_json(key, prompt, cls):
        seen["prompt"] = prompt
        return cls.model_validate({
            "name": "Partial 1",
            "year": None,
            "questions": [{
                "number": "1A",
                "text": "Describe the first phase",
                "context": "Given the description of photosynthesis",
                "confidence": "high",
            }],
        })

    monkeypatch.setattr(exam_extraction.gemini, "generate_json", fake_json)
    upload_exam(client, subject)

    prompt = seen["prompt"]
    assert "subquestions" in prompt
    assert "common context" in prompt
    assert "year only if it is explicit" in prompt
    assert "Never guess" in prompt
    assert "Do not include solutions, answers" in prompt


def test_pdf_exam_is_extracted_after_text_processing(client, subject, monkeypatch):
    from app.services import gemini, processing

    monkeypatch.setattr(processing, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(gemini, "extract_text", lambda key, data, mime: "1. Define the cell")
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": 2023,
            "questions": [{
                "number": "1",
                "text": "Define the cell",
                "context": "",
                "confidence": "medium",
            }],
        }),
    )

    response = client.post(
        f"/subjects/{subject['id']}/files",
        params={"kind": "exam"},
        files=[("files", ("exam.pdf", b"%PDF-1.4", "application/pdf"))],
    )
    assert response.status_code == 201

    file_detail = client.get(f"/files/{response.json()['accepted'][0]['id']}").json()
    exams = client.get(f"/subjects/{subject['id']}/exams").json()

    assert file_detail["status"] == "processed"
    assert file_detail["extracted_text"] == "1. Define the cell"
    assert exams[0]["year"] == 2023
    assert exams[0]["questions"][0]["number"] == "1"


def test_exact_duplicate_questions_are_removed_once(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": None,
            "questions": [
                {"number": "1", "text": "What is mitosis?", "context": "", "confidence": "high"},
                {"number": "2", "text": "what is mitosis?", "context": "", "confidence": "high"},
                {"number": "3", "text": "Define meiosis", "context": "", "confidence": "high"},
            ],
        }),
    )

    upload_exam(client, subject)
    exam = client.get(f"/subjects/{subject['id']}/exams").json()[0]

    assert len(exam["questions"]) == 2
    assert [question["text"] for question in exam["questions"]] == [
        "What is mitosis?",
        "Define meiosis",
    ]


def test_combined_lettered_subquestions_are_split_with_shared_context(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": "Parcial",
            "year": 2025,
            "questions": [{
                "number": "2",
                "text": "Considere la mitosis.\n(a) Defina la profase.\n(b) Explique la metafase.",
                "context": "En una célula eucariota",
                "confidence": "high",
            }],
        }),
    )

    upload_exam(client, subject)
    questions = client.get(f"/subjects/{subject['id']}/exams").json()[0]["questions"]

    assert [question["number"] for question in questions] == ["2A", "2B"]
    assert [question["text"] for question in questions] == [
        "Defina la profase.",
        "Explique la metafase.",
    ]
    assert all("Considere la mitosis." in question["context"] for question in questions)
    assert all("En una célula eucariota" in question["context"] for question in questions)


def test_combined_parts_keep_numbering_when_model_already_returns_suffix(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": 2024,
            "questions": [{
                "number": "3A",
                "text": "(a) Defina la célula.\n(b) Describa el núcleo.",
                "context": "",
                "confidence": "high",
            }],
        }),
    )

    upload_exam(client, subject)
    questions = client.get(f"/subjects/{subject['id']}/exams").json()[0]["questions"]
    assert [question["number"] for question in questions] == ["3A", "3B"]


def test_nonconsecutive_or_single_letter_markers_are_not_split():
    assert exam_extraction.split_subquestions("(a) One subpart only") == []
    assert exam_extraction.split_subquestions("(a) First\n(c) Third") == []
    assert exam_extraction.split_subquestions("Text mentions a) inline only") == []


def test_same_question_text_with_different_contexts_is_not_deduplicated(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": 2025,
            "questions": [
                {"number": "1", "text": "Explique el proceso.", "context": "Durante la mitosis", "confidence": "high"},
                {"number": "2", "text": "Explique el proceso.", "context": "Durante la meiosis", "confidence": "high"},
            ],
        }),
    )

    upload_exam(client, subject)
    questions = client.get(f"/subjects/{subject['id']}/exams").json()[0]["questions"]
    assert len(questions) == 2
    assert {question["context"] for question in questions} == {
        "Durante la mitosis", "Durante la meiosis",
    }


def test_no_questions_marks_extraction_for_review(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": "Partial",
            "year": None,
            "questions": [],
        }),
    )

    upload_exam(client, subject)
    exam = client.get(f"/subjects/{subject['id']}/exams").json()[0]

    assert exam["status"] == "pending"
    assert exam["questions"] == []
    assert "No questions" in exam["error"]


def test_exam_extraction_error_can_be_retried(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")

    def fail(key, prompt, cls):
        from app.services.gemini import GeminiError
        raise GeminiError("Temporary Gemini failure", retryable=True)

    monkeypatch.setattr(exam_extraction.gemini, "generate_json", fail)
    uploaded = upload_exam(client, subject)

    exams = client.get(f"/subjects/{subject['id']}/exams").json()
    assert exams[0]["status"] == "pending"
    assert exams[0]["error"] == "Temporary Gemini failure"

    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": "Partial",
            "year": 2022,
            "questions": [{
                "number": "1",
                "text": "Recovered question",
                "context": "",
                "confidence": "high",
            }],
        }),
    )

    response = client.post(f"/exams/{exams[0]['id']}/extract")
    assert response.status_code == 200
    assert response.json()["year"] == 2022
    assert response.json()["questions"][0]["text"] == "Recovered question"
    assert client.get(f"/files/{uploaded['id']}").json()["status"] == "processed"


def test_editing_metadata_does_not_confirm_pending_questions(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": None,
            "questions": [{
                "number": "1",
                "text": "Question",
                "context": "",
                "confidence": "high",
            }],
        }),
    )

    upload_exam(client, subject)
    exam = client.get(f"/subjects/{subject['id']}/exams").json()[0]

    response = client.patch(
        f"/exams/{exam['id']}",
        json={"name": "Final exam", "year": 2025},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending"


def test_invalid_question_edit_is_rejected(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": None,
            "questions": [{
                "number": "1",
                "text": "Question",
                "context": "",
                "confidence": "high",
            }],
        }),
    )

    upload_exam(client, subject)
    exam = client.get(f"/subjects/{subject['id']}/exams").json()[0]
    question_id = exam["questions"][0]["id"]

    blank = client.patch(
        f"/exam-questions/{question_id}",
        json={"number": "1", "text": "   ", "context": "", "status": "confirmed"},
    )
    unknown_status = client.patch(
        f"/exam-questions/{question_id}",
        json={"number": "1", "text": "Question", "context": "", "status": "unknown"},
    )

    assert blank.status_code == 422
    assert unknown_status.status_code == 422


def test_missing_exam_and_question_return_404(client):
    assert client.get("/exams/99999").status_code == 404

    response = client.patch(
        "/exam-questions/99999",
        json={"text": "Question", "status": "confirmed"},
    )
    assert response.status_code == 404


def test_deleting_subject_removes_its_exams(client, subject, monkeypatch):
    monkeypatch.setattr(exam_extraction, "get_api_key", lambda db: "fake-key")
    monkeypatch.setattr(
        exam_extraction.gemini,
        "generate_json",
        lambda key, prompt, cls: cls.model_validate({
            "name": None,
            "year": None,
            "questions": [{
                "number": "1",
                "text": "Question",
                "context": "",
                "confidence": "high",
            }],
        }),
    )

    upload_exam(client, subject)
    assert client.get(f"/subjects/{subject['id']}/exams").json()

    deleted = client.delete(f"/subjects/{subject['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/subjects/{subject['id']}/exams").status_code == 404
