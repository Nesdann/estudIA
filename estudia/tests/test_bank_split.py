from pathlib import Path

from app.config import settings
from app.services.bank_split import split_markdown


SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_sample_split_has_nine_h2_pieces(monkeypatch):
    monkeypatch.setattr(settings, "min_words", 10)
    text = (SAMPLES / "material_biologia_celular.md").read_text()

    pieces, warnings = split_markdown(text, "material_biologia_celular.md")

    assert warnings == []
    assert len(pieces) == 9
    assert all("Biología celular – Apunte" not in p.heading_path for p in pieces)
    assert [p.heading_path for p in pieces] == [
        "La membrana plasmática",
        "Transporte a través de la membrana",
        "La mitocondria",
        "El núcleo",
        "Ribosomas, retículo y aparato de Golgi",
        "Lisosomas",
        "Ciclo celular y mitosis",
        "Meiosis",
        "Síntesis de proteínas",
    ]


def test_code_fence_hash_is_not_a_heading(monkeypatch):
    monkeypatch.setattr(settings, "min_words", 10)
    text = "# Real title\n\nIntro.\n\n```python\n# This is code, not heading\nprint('x')\n```\n"

    pieces, _ = split_markdown(text, "code.md")

    assert all("This is code" not in piece.heading_path for piece in pieces)


def test_long_section_splits_at_paragraphs(monkeypatch):
    monkeypatch.setattr(settings, "target_words", 20)
    monkeypatch.setattr(settings, "max_words", 40)
    monkeypatch.setattr(settings, "min_words", 10)
    text = "# Title\n\n## Long section\n\n" + "\n\n".join(
        f"Paragraph {i}: " + "word " * 15 for i in range(8)
    )

    pieces, _ = split_markdown(text, "long.md")

    assert len(pieces) >= 5
    assert all(piece.word_count <= settings.max_words for piece in pieces)
    assert [piece.part for piece in pieces] == list(range(1, len(pieces) + 1))


def test_fenced_code_and_table_remain_in_piece(monkeypatch):
    monkeypatch.setattr(settings, "target_words", 20)
    monkeypatch.setattr(settings, "max_words", 40)
    monkeypatch.setattr(settings, "min_words", 10)
    text = "# Title\n\n## Long section\n\n" + "word " * 40 + "\n\n```text\n# code\n```\n\n| A | B |\n|---|---|\n| 1 | 2 |"

    pieces, _ = split_markdown(text, "blocks.md")

    assert any("```text" in piece.text and "| A | B |" in piece.text for piece in pieces)
