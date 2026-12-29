import os

from app.config import settings
from app.services import gemini, processing

PDF = b"%PDF-1.4 fake pdf content"
JPG = b"\xff\xd8\xff\xe0 fake jpg content"
PNG = b"\x89PNG\r\n\x1a\n fake png content"


def upload(client, subject_id, files, kind="material"):
    return client.post(
        f"/subjects/{subject_id}/files",
        params={"kind": kind},
        files=[("files", f) for f in files],
    )


def stored_files():
    return os.listdir(settings.upload_dir)


def test_markdown_is_processed_without_api_key(client, subject):
    r = upload(client, subject["id"], [("notes.md", b"# Cell\nThe cell is...", "text/markdown")])
    assert r.status_code == 201
    file_id = r.json()["accepted"][0]["id"]
    detail = client.get(f"/files/{file_id}").json()
    assert detail["status"] == "processed"
    assert "The cell is" in detail["extracted_text"]


def test_pdf_without_api_key_stays_pending(client, subject):
    r = upload(client, subject["id"], [("a.pdf", PDF, "application/pdf")])
    file_id = r.json()["accepted"][0]["id"]
    detail = client.get(f"/files/{file_id}").json()
    assert detail["status"] == "pending"
    assert "API key" in detail["error"]
    listed = client.get(f"/subjects/{subject['id']}/files").json()
    assert listed[0]["id"] == file_id
    assert listed[0]["error"] == detail["error"]


def test_pdf_processed_with_gemini(client, subject, monkeypatch):
    monkeypatch.setattr(processing, "get_api_key", lambda db: "fake-key-123456")
    monkeypatch.setattr(gemini, "extract_text", lambda k, d, m: "Extracted text")
    r = upload(client, subject["id"], [("a.pdf", PDF, "application/pdf")], kind="exam")
    detail = client.get(f"/files/{r.json()['accepted'][0]['id']}").json()
    assert detail["status"] == "processed"
    assert detail["kind"] == "exam"
    assert detail["extracted_text"] == "Extracted text"


def test_text_pdf_is_processed_locally_without_gemini(client, subject, monkeypatch):
    monkeypatch.setattr(processing, "_extract_pdf_locally", lambda path: "Local PDF text " * 20)
    monkeypatch.setattr(processing, "get_api_key", lambda db: None)
    r = upload(client, subject["id"], [("notes.pdf", PDF, "application/pdf")])
    assert r.status_code == 201
    file_id = r.json()["accepted"][0]["id"]
    detail = client.get(f"/files/{file_id}").json()
    assert detail["status"] == "processed"
    assert "Local PDF text" in detail["extracted_text"]


def test_quota_error_leaves_pending_and_retry_works(client, subject, monkeypatch):
    monkeypatch.setattr(processing, "get_api_key", lambda db: "fake-key-123456")

    def quota(*a):
        raise gemini.GeminiError("Gemini API error (429).", retryable=True)

    monkeypatch.setattr(gemini, "extract_text", quota)
    r = upload(client, subject["id"], [("p.jpg", JPG, "image/jpeg")])
    fid = r.json()["accepted"][0]["id"]
    assert client.get(f"/files/{fid}").json()["status"] == "pending"

    monkeypatch.setattr(gemini, "extract_text", lambda k, d, m: "Now it works")
    assert client.post(f"/files/{fid}/retry").status_code == 202
    assert client.get(f"/files/{fid}").json()["status"] == "processed"


def test_non_retryable_error_marks_failed(client, subject, monkeypatch):
    monkeypatch.setattr(processing, "get_api_key", lambda db: "fake-key-123456")
    monkeypatch.setattr(gemini, "extract_text", lambda k, d, m: "   ")
    r = upload(client, subject["id"], [("a.pdf", PDF, "application/pdf")])
    assert client.get(f"/files/{r.json()['accepted'][0]['id']}").json()["status"] == "failed"


def test_rejects_bad_files_but_keeps_valid_ones(client, subject):
    r = upload(
        client,
        subject["id"],
        [
            ("virus.exe", b"MZ...", "application/octet-stream"),
            ("fake.pdf", b"not a pdf", "application/pdf"),
            ("empty.md", b"", "text/markdown"),
            ("ok.md", b"# ok", "text/markdown"),
        ],
    )
    body = r.json()
    assert [f["original_name"] for f in body["accepted"]] == ["ok.md"]
    assert {x["filename"] for x in body["rejected"]} == {"virus.exe", "fake.pdf", "empty.md"}
    assert len(stored_files()) == 1  # rejected files are never written to disk


def test_duplicate_in_same_subject_rejected(client, subject):
    f = ("notes.md", b"# same", "text/markdown")
    upload(client, subject["id"], [f])
    r = upload(client, subject["id"], [("copy.md", b"# same", "text/markdown")])
    assert r.json()["accepted"] == []
    assert "Already uploaded" in r.json()["rejected"][0]["reason"]


def test_stored_name_never_uses_original_name(client, subject):
    upload(client, subject["id"], [("../../evil.md", b"# x", "text/markdown")])
    assert all("evil" not in n for n in stored_files())


def test_too_large_rejected(client, subject, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0)  # limit becomes 0 bytes
    r = upload(client, subject["id"], [("a.md", b"# x", "text/markdown")])
    assert "larger than" in r.json()["rejected"][0]["reason"]


def test_list_filter_and_delete(client, subject):
    upload(client, subject["id"], [("m.md", b"# m", "text/markdown")], kind="material")
    upload(client, subject["id"], [("e.md", b"# e", "text/markdown")], kind="exam")
    assert len(client.get(f"/subjects/{subject['id']}/files").json()) == 2
    exams = client.get(f"/subjects/{subject['id']}/files", params={"kind": "exam"}).json()
    assert [f["original_name"] for f in exams] == ["e.md"]

    assert client.delete(f"/files/{exams[0]['id']}").status_code == 204
    assert len(stored_files()) == 1
    assert client.get(f"/files/{exams[0]['id']}").status_code == 404


def test_delete_subject_deletes_files_from_disk(client, subject):
    upload(client, subject["id"], [("m.md", b"# m", "text/markdown")])
    assert len(stored_files()) == 1
    assert client.delete(f"/subjects/{subject['id']}").status_code == 204
    assert stored_files() == []


def test_upload_to_missing_subject(client):
    r = upload(client, 999, [("m.md", b"# m", "text/markdown")])
    assert r.status_code == 404


def test_retry_processed_file_conflict(client, subject):
    r = upload(client, subject["id"], [("m.md", b"# m", "text/markdown")])
    assert client.post(f"/files/{r.json()['accepted'][0]['id']}/retry").status_code == 409


def test_delete_only_exam_preserves_material(client, subject):
    material = upload(client, subject["id"], [("m.md", b"# m", "text/markdown")], kind="material")
    exam = upload(client, subject["id"], [("e.md", b"# e", "text/markdown")], kind="exam")

    exam_id = exam.json()["accepted"][0]["id"]
    assert client.delete(f"/files/{exam_id}").status_code == 204

    files = client.get(f"/subjects/{subject['id']}/files").json()
    assert [item["id"] for item in files] == [material.json()["accepted"][0]["id"]]
    assert client.get(f"/subjects/{subject['id']}/files", params={"kind": "exam"}).json() == []


def test_png_is_accepted(client, subject):
    r = upload(client, subject["id"], [("image.png", PNG, "image/png")])
    assert r.status_code == 201
    assert r.json()["rejected"] == []
    assert r.json()["accepted"][0]["mime_type"] == "image/png"


def test_fake_png_is_rejected(client, subject):
    r = upload(client, subject["id"], [("fake.png", b"not a png", "image/png")])
    assert r.status_code == 201
    assert r.json()["accepted"] == []
    assert "real PNG" in r.json()["rejected"][0]["reason"]
