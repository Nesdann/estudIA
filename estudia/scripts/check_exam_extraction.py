"""Real Gemini integration check for structured exam extraction.

Requirements:
- Start the server: uvicorn app.main:app
- Configure GEMINI_API_KEY in .env or environment
- Run: python scripts/check_exam_extraction.py
"""

import argparse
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()

    http = httpx.Client(base_url=args.base_url, timeout=180)

    try:
        http.get("/health")
    except httpx.ConnectError:
        fail("Server is not running. Start it with uvicorn app.main:app")

    key = os.getenv("GEMINI_API_KEY")
    if key:
        response = http.put("/settings/api-key", json={"api_key": key})
        if response.status_code != 200:
            fail(f"Gemini rejected API key: {response.status_code} {response.text}")
    else:
        status = http.get("/settings/api-key")
        if status.status_code != 200 or not status.json()["configured"]:
            fail("No Gemini API key configured")

    name = f"Real exam extraction {int(time.time())}"
    created = http.post("/subjects", json={"name": name})
    if created.status_code != 201:
        fail(f"Could not create subject: {created.text}")
    subject = created.json()

    exam_path = SAMPLES / "examen_2025.md"
    uploaded = http.post(
        f"/subjects/{subject['id']}/files",
        params={"kind": "exam"},
        files=[("files", (exam_path.name, exam_path.read_bytes(), "text/markdown"))],
    )
    if uploaded.status_code != 201:
        fail(f"Could not upload exam: {uploaded.text}")

    file_data = uploaded.json()["accepted"][0]
    deadline = time.time() + args.timeout

    while time.time() < deadline:
        detail = http.get(f"/files/{file_data['id']}")
        if detail.status_code == 200 and detail.json()["status"] == "processed":
            break
        time.sleep(2)
    else:
        fail("The exam file was not processed before timeout")

    exams = http.get(f"/subjects/{subject['id']}/exams")
    if exams.status_code != 200:
        fail(f"Could not list extracted exams: {exams.text}")

    exam = exams.json()[0] if exams.json() else None
    while exam is None and time.time() < deadline:
        time.sleep(1)
        exams = http.get(f"/subjects/{subject['id']}/exams")
        if exams.status_code == 200:
            exam = exams.json()[0] if exams.json() else None

    if not exam:
        fail("No exam extraction was created")

    while time.time() < deadline:
        if exam["questions"]:
            break
        retried = http.post(f"/exams/{exam['id']}/extract")
        if retried.status_code == 200:
            exam = retried.json()
        elif retried.status_code not in {429, 503}:
            fail(f"Exam extraction failed: {retried.status_code} {retried.text}")
        if not exam["questions"]:
            time.sleep(3)

    if not exam["questions"]:
        fail(f"Gemini did not extract questions: {exam.get('error')}")

    if exam["year"] != 2025:
        fail(f"Expected year 2025, got {exam['year']}")

    if len(exam["questions"] ) < 3:
        fail(f"Expected at least 3 questions, got {len(exam['questions'])}")

    print("REAL GEMINI EXAM EXTRACTION PASSED")
    print(f"Exam: {exam['name']}")
    print(f"Year: {exam['year']}")
    print(f"Questions: {len(exam['questions'])}")
    for question in exam["questions"]:
        print(f"  {question['number']}: {question['text']}")

    if not args.keep:
        deleted = http.delete(f"/subjects/{subject['id']}")
        if deleted.status_code != 204:
            fail(f"Could not clean up subject: {deleted.text}")
        print("Test subject deleted")
    else:
        print(f"Test subject kept: {subject['id']}")


if __name__ == "__main__":
    main()
