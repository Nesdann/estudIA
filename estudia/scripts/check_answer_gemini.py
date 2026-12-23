"""Real Gemini integration check for evidence-based question answers."""

import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()
SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    sys.exit(1)


def wait_for_json(http: httpx.Client, url: str, timeout: int = 180) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = http.get(url)
        if response.status_code == 200:
            return response.json()
        time.sleep(1)
    fail(f"Timed out waiting for {url}")


def main() -> None:
    http = httpx.Client(base_url="http://127.0.0.1:8000", timeout=180)

    try:
        if http.get("/health").status_code != 200:
            fail("Server is not healthy")
    except httpx.ConnectError:
        fail("Server is not running. Start uvicorn app.main:app first.")

    key = os.getenv("GEMINI_API_KEY")
    if key:
        response = http.put("/settings/api-key", json={"api_key": key})
        if response.status_code != 200:
            fail(f"Could not configure Gemini: {response.status_code} {response.text}")
    else:
        status = http.get("/settings/api-key")
        if status.status_code != 200 or not status.json()["configured"]:
            fail("No Gemini API key configured")

    name = f"Real answer bank {int(time.time())}"
    subject = http.post("/subjects", json={"name": name})
    if subject.status_code != 201:
        fail(f"Could not create subject: {subject.text}")
    subject_id = subject.json()["id"]

    material = SAMPLES / "material_biologia_celular.md"
    material_upload = http.post(
        f"/subjects/{subject_id}/files",
        params={"kind": "material"},
        files=[("files", (material.name, material.read_bytes(), "text/markdown"))],
    )
    if material_upload.status_code != 201:
        fail(f"Could not upload material: {material_upload.text}")

    exam = SAMPLES / "examen_2025.md"
    exam_upload = http.post(
        f"/subjects/{subject_id}/files",
        params={"kind": "exam"},
        files=[("files", (exam.name, exam.read_bytes(), "text/markdown"))],
    )
    if exam_upload.status_code != 201:
        fail(f"Could not upload exam: {exam_upload.text}")

    deadline = time.time() + 180
    while time.time() < deadline:
        files = http.get(f"/subjects/{subject_id}/files").json()
        if all(file["status"] == "processed" for file in files):
            break
        time.sleep(1)
    else:
        fail("Files were not processed before timeout")

    exam_detail = http.get(f"/subjects/{subject_id}/exams")
    if exam_detail.status_code == 200:
        exam_rows = exam_detail.json()
        if exam_rows:
            exam_id = exam_rows[0]["id"]
            extracted = http.post(f"/exams/{exam_id}/extract")
            if extracted.status_code == 200:
                exam_row = extracted.json()
            else:
                exam_row = exam_rows[0]
        else:
            exam_row = None
    else:
        exam_row = None

    # The Markdown exam is also sent through the automatic extractor.
    if not exam_row or not exam_row.get("questions"):
        deadline = time.time() + 180
        while time.time() < deadline:
            exam_detail = http.get(f"/subjects/{subject_id}/exams")
            if exam_detail.status_code == 200:
                rows = exam_detail.json()
                if rows and rows[0].get("questions"):
                    exam_row = rows[0]
                    break
                if rows:
                    retry = http.post(f"/exams/{rows[0]['id']}/extract")
                    if retry.status_code == 200 and retry.json().get("questions"):
                        exam_row = retry.json()
                        break
            time.sleep(2)

    if not exam_row or not exam_row.get("questions"):
        fail("No real exam questions could be extracted")

    question = exam_row["questions"][0]

    bank = http.post(f"/subjects/{subject_id}/bank/build")
    if bank.status_code != 202:
        fail(f"Could not start bank build: {bank.status_code} {bank.text}")
    bank_id = bank.json()["build_id"]

    deadline = time.time() + 180
    while time.time() < deadline:
        result = http.get(f"/subjects/{subject_id}/bank")
        if result.status_code == 200:
            data = result.json()
            if data["build"]["id"] == bank_id and data["build"]["status"] in {"done", "failed"}:
                if data["build"]["status"] == "failed":
                    fail(data["build"]["error"] or "Bank build failed")
                break
        time.sleep(1)
    else:
        fail("Bank build timed out")

    body = None
    for attempt in range(3):
        answer = http.post(f"/questions/{question['id']}/answer")
        if answer.status_code != 200:
            fail(f"Could not generate answer: {answer.status_code} {answer.text}")
        body = answer.json()
        if body["status"] != "missing" and body["evidence"]:
            break
        time.sleep(3)

    if body["status"] == "missing":
        fail(f"The answer is missing: {body['error']}")

    if not body["evidence"]:
        fail("Gemini produced no valid exact evidence from a bank piece")

    for evidence in body["evidence"]:
        piece = http.get(f"/pieces/{evidence['piece_id']}")
        if piece.status_code != 200:
            fail(f"Evidence references missing piece {evidence['piece_id']}")
        if evidence["excerpt"] not in piece.json()["text"]:
            fail("Evidence excerpt was not found exactly in the piece")

    print("REAL GEMINI ANSWER BANK PASSED")
    print(f"Question: {question['text']}")
    print(f"Status: {body['status']} | confidence: {body['confidence']}")
    print(f"Answer: {body['content']}")
    print(f"Concepts: {', '.join(body['concepts'])}")
    print(f"Evidence pieces: {[e['piece_id'] for e in body['evidence']]}")

    deleted = http.delete(f"/subjects/{subject_id}")
    if deleted.status_code != 204:
        fail(f"Could not clean up subject: {deleted.text}")
    print("Test subject deleted")


if __name__ == "__main__":
    main()
