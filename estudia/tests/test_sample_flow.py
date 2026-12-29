"""Full flow with the real sample files (Gemini mocked)."""
import re
from pathlib import Path

from app.services import ai_tasks, gemini, processing

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_full_flow_with_sample_files(client, subject, monkeypatch):
    monkeypatch.setattr(ai_tasks, "get_api_key", lambda db: "fake-key-123456")
    monkeypatch.setattr(processing, "get_api_key", lambda db: "fake-key-123456")
    monkeypatch.setattr(
        gemini, "extract_text", lambda k, d, m: "Fotosintesis y fermentacion (from PDF)"
    )
    def fake_json(key, prompt, model_cls):
        if model_cls is ai_tasks.TopicExamClassification:
            exam_sources = re.findall(r"'exam_file_id': (\d+), 'exam_name': '([^']+)'", prompt)
            quotes = {
                "examen_2023.md": "¿Dónde se produce el ATP en la célula?",
                "examen_2024.md": "estructura de la mitocondria",
                "examen_2025.md": "rol de la mitocondria",
            }
            return model_cls.model_validate({"matches": [
                {"exam_file_id": int(exam_id), "topics": [{"topic_name": "Mitocondria", "quote": quotes[exam_name]}]}
                for exam_id, exam_name in exam_sources
            ]})
        return model_cls.model_validate(
            {"topics": [{"name": "Mitocondria", "importance": 5, "exam_frequency": 999}]}
        )

    monkeypatch.setattr(gemini, "generate_json", fake_json)
    monkeypatch.setattr(gemini, "generate_text", lambda k, p: "## Mitocondria\n- **ATP**")

    sid = subject["id"]

    def up(name, kind, mime):
        r = client.post(
            f"/subjects/{sid}/files", params={"kind": kind},
            files=[("files", (name, (SAMPLES / name).read_bytes(), mime))],
        )
        assert r.json()["rejected"] == [], r.json()

    up("material_biologia_celular.md", "material", "text/markdown")
    up("material_metabolismo.pdf", "material", "application/pdf")
    for y in (2023, 2024, 2025):
        up(f"examen_{y}.md", "exam", "text/markdown")

    files = client.get(f"/subjects/{sid}/files").json()
    assert len(files) == 5 and all(f["status"] == "processed" for f in files)

    analysis = client.post(f"/subjects/{sid}/topics/analyze").json()
    assert analysis["warnings"] == [] and analysis["topics"][0]["name"] == "Mitocondria"
    assert analysis["topics"][0]["exam_frequency"] == 3

    summary = client.post(f"/subjects/{sid}/summaries").json()
    assert "ATP" in summary["summary"]["content"]
