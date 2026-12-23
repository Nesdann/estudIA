"""
End-to-end test against a RUNNING server and the REAL Gemini API.

  1. Start the server:   uvicorn app.main:app --reload
  2. Run this script:    GEMINI_API_KEY=your_key python scripts/smoke_test.py
     (Windows PowerShell: $env:GEMINI_API_KEY="your_key"; python scripts/smoke_test.py)

It uploads the sample files, waits for the extraction, analyzes the topics and
generates a summary. If the key is already saved in the server, the variable is optional.
Use --keep to keep the test subject so you can look at it in /docs.
"""
import argparse
import os
import sys
import time
from pathlib import Path

import httpx

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
MIME = {".md": "text/markdown", ".pdf": "application/pdf", ".jpg": "image/jpeg"}
FILES = [
    ("material_biologia_celular.md", "material"),
    ("material_metabolismo.pdf", "material"),
    ("examen_2023.md", "exam"),
    ("examen_2024.md", "exam"),
    ("examen_2025.md", "exam"),
]


def step(title: str) -> None:
    print(f"\n== {title}")


def ok(msg: str) -> None:
    print(f"   OK   {msg}")


def fail(msg: str) -> None:
    print(f"   FAIL {msg}")
    sys.exit(1)


def check(response: httpx.Response, expected: int, what: str) -> dict | list | None:
    if response.status_code != expected:
        fail(f"{what}: HTTP {response.status_code} -> {response.text[:400]}")
    return response.json() if response.content else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--keep", action="store_true", help="do not delete the test subject")
    parser.add_argument("--timeout", type=int, default=180, help="seconds to wait for extraction")
    args = parser.parse_args()
    http = httpx.Client(base_url=args.base_url, timeout=180)

    step("0. Server")
    try:
        check(http.get("/health"), 200, "health")
    except httpx.ConnectError:
        fail(f"Cannot reach {args.base_url}. Start it with: uvicorn app.main:app --reload")
    ok("server is up")

    step("1. API key (UC-01)")
    key = os.getenv("GEMINI_API_KEY")
    if key:
        status = check(http.put("/settings/api-key", json={"api_key": key}), 200, "save key")
        ok(f"key accepted by Gemini: {status['masked']}")
    else:
        status = check(http.get("/settings/api-key"), 200, "key status")
        if not status["configured"]:
            fail("No key. Set GEMINI_API_KEY or save it with PUT /settings/api-key.")
        ok(f"using the key already configured in the server: {status['masked']}")

    step("2. Subject (UC-08)")
    name = f"Smoke test {int(time.time())}"
    subject = check(http.post("/subjects", json={"name": name}), 201, "create subject")
    sid = subject["id"]
    ok(f"subject {sid}: {name}")

    step("3. Upload material and old exams (UC-02, UC-03)")
    for filename, kind in FILES:
        path = SAMPLES / filename
        files = {"files": (filename, path.read_bytes(), MIME[path.suffix])}
        body = check(http.post(f"/subjects/{sid}/files", params={"kind": kind}, files=files), 201, filename)
        if body["rejected"]:
            fail(f"{filename} rejected: {body['rejected']}")
        ok(f"{kind:8} {filename}")

    step("4. Extraction in the background (UC-04)")
    deadline = time.time() + args.timeout
    while True:
        listing = check(http.get(f"/subjects/{sid}/files"), 200, "list files")
        pending = [f for f in listing if f["status"] == "pending" and not f["error"]]
        if not pending or time.time() > deadline:
            break
        time.sleep(2)
    for f in listing:
        print(f"   {f['status']:9} {f['original_name']}" + (f"  -> {f['error']}" if f["error"] else ""))
    if any(f["status"] != "processed" for f in listing):
        fail("Some files are not processed (see errors above). Fix that and run again.")
    pdf = next(f for f in listing if f["original_name"].endswith(".pdf"))
    text = check(http.get(f"/files/{pdf['id']}"), 200, "pdf detail")["extracted_text"] or ""
    print("   PDF text extracted by Gemini (first 200 chars):\n   " + text[:200].replace("\n", "\n   "))
    if "fotos" not in text.lower():
        fail("The PDF text does not contain the expected word 'fotosintesis'. Extraction looks wrong.")
    ok("the PDF extraction contains the expected content")

    step("5. Important topics (UC-05)")
    result = check(http.post(f"/subjects/{sid}/topics/analyze"), 200, "analyze topics")
    for t in result["topics"]:
        print(f"   [{t['importance']}/5] {t['name']}  (in {t['exam_frequency']} exams)")
    for w in result["warnings"]:
        print(f"   warning: {w}")
    names = " ".join(t["name"].lower() for t in result["topics"])
    if len(result["topics"]) < 3:
        fail("Fewer than 3 topics returned.")
    if "mitocondria" not in names and "atp" not in names and "respiraci" not in names:
        fail("Expected a topic about mitochondria / cellular respiration (it is in all 3 exams).")
    ok(f"{len(result['topics'])} topics, the repeated exam topics are present")

    step("6. Summary (UC-06)")
    result = check(http.post(f"/subjects/{sid}/summaries"), 201, "create summary")
    content = result["summary"]["content"]
    print("   " + content[:700].replace("\n", "\n   ") + "\n   [...]")
    if len(content) < 200 or "ATP" not in content:
        fail("The summary looks too short or misses 'ATP'.")
    ok(f"summary of {len(content)} characters about {len(result['summary']['topics_included'])} topics")

    if args.keep:
        print(f"\nKept subject {sid}. Look at it in {args.base_url}/docs")
    else:
        check(http.delete(f"/subjects/{sid}"), 204, "cleanup")
        ok("test subject deleted")
    print("\nALL STEPS PASSED")


if __name__ == "__main__":
    main()
