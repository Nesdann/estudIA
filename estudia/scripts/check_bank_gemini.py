"""Real Gemini integration check for study-material bank classification."""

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
        health = http.get("/health")
        if health.status_code != 200:
            fail(f"Server health check failed: {health.status_code}")
    except httpx.ConnectError:
        fail("Server is not running. Start uvicorn app.main:app first.")

    key = os.getenv("GEMINI_API_KEY")
    if key:
        response = http.put("/settings/api-key", json={"api_key": key})
        if response.status_code != 200:
            fail(f"Gemini rejected API key: {response.status_code} {response.text}")
    else:
        status = http.get("/settings/api-key")
        if status.status_code != 200 or not status.json()["configured"]:
            fail("No Gemini API key configured")

    name = f"Real bank classification {int(time.time())}"
    created = http.post("/subjects", json={"name": name})
    if created.status_code != 201:
        fail(f"Could not create subject: {created.text}")
    subject = created.json()

    material = SAMPLES / "material_biologia_celular.md"
    uploaded = http.post(
        f"/subjects/{subject['id']}/files",
        params={"kind": "material"},
        files=[("files", (material.name, material.read_bytes(), "text/markdown"))],
    )
    if uploaded.status_code != 201:
        fail(f"Could not upload material: {uploaded.text}")

    file_id = uploaded.json()["accepted"][0]["id"]
    deadline = time.time() + args.timeout
    while time.time() < deadline:
        detail = http.get(f"/files/{file_id}")
        if detail.status_code == 200:
            if detail.json()["status"] == "processed":
                break
            if detail.json()["status"] == "failed":
                fail(detail.json()["error"] or "Material processing failed")
        time.sleep(1)
    else:
        fail("Material processing timed out")

    started = http.post(f"/subjects/{subject['id']}/bank/build")
    if started.status_code != 202:
        fail(f"Bank build failed to start: {started.status_code} {started.text}")
    build_id = started.json()["build_id"]

    bank = None
    while time.time() < deadline:
        response = http.get(f"/subjects/{subject['id']}/bank")
        if response.status_code == 200:
            bank = response.json()
            if bank["build"]["id"] == build_id and bank["build"]["status"] in {"done", "failed"}:
                break
        time.sleep(1)
    else:
        fail("Bank build timed out")

    if not bank or bank["build"]["status"] != "done":
        fail(f"Bank build failed: {bank and bank['build'].get('error')}")

    print("REAL GEMINI BANK CLASSIFICATION PASSED")
    print(f"Fallback used: {bank['build']['fallback_used']}")
    print(f"Topics: {len(bank['topics'])}")

    for topic in bank["topics"]:
        print(f"\nTOPIC: {topic['name']}")
        if topic["description"]:
            print(f"  {topic['description']}")
        for subtopic in topic["subtopics"]:
            print(f"  SUBTOPIC: {subtopic['name']} | pieces={subtopic['piece_count']} | words={subtopic['words']}")

    if not args.keep:
        deleted = http.delete(f"/subjects/{subject['id']}")
        if deleted.status_code != 204:
            fail(f"Could not clean up subject: {deleted.text}")
        print("\nTest subject deleted")
    else:
        print(f"\nTest subject kept: {subject['id']}")


if __name__ == "__main__":
    main()
