from app.services.bank_structure import (
    PieceInput,
    Structure,
    TopicProposal,
    SubtopicProposal,
    normalize_structure,
)


def test_normalize_drops_unknown_and_merges_duplicates():
    pieces = [
        PieceInput(1, "ATP", 100, "ATP preview"),
        PieceInput(2, "Membrane", 100, "Membrane preview"),
        PieceInput(3, "Nucleus", 100, "Nucleus preview"),
    ]
    structure = Structure(topics=[
        TopicProposal(name="Energy", subtopics=[
            SubtopicProposal(name="ATP", piece_ids=[1, 999, 1]),
        ]),
        TopicProposal(name="energy", subtopics=[
            SubtopicProposal(name="Membrana", piece_ids=[2]),
        ]),
        TopicProposal(name="", subtopics=[
            SubtopicProposal(name="", piece_ids=[999]),
        ]),
    ])

    result = normalize_structure(structure, pieces)

    all_ids = [piece_id for topic in result.topics for sub in topic.subtopics for piece_id in sub.piece_ids]
    assert all_ids.count(1) == 1
    assert 999 not in all_ids
    assert 3 in [piece_id for topic in result.topics for sub in topic.subtopics for piece_id in sub.piece_ids if piece_id == 3] or any(
        sub.name == "Unclassified" and 3 in sub.piece_ids
        for topic in result.topics for sub in topic.subtopics
    )
    assert any(topic.name == "Unclassified" for topic in result.topics)


def test_normalize_marks_small_and_large_subtopics(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "subtopic_min_words", 150)

    pieces = [PieceInput(i, f"Section {i}", 40 if i < 3 else 3000, "preview") for i in range(1, 14)]
    structure = Structure(topics=[TopicProposal(name="Main", subtopics=[
        SubtopicProposal(name="Small", piece_ids=[1, 2]),
        SubtopicProposal(name="Neighbor", piece_ids=[3]),
        SubtopicProposal(name="Huge", piece_ids=[13]),
    ] + [SubtopicProposal(name=f"Extra {i}", piece_ids=[i]) for i in range(4, 13)])])

    result = normalize_structure(structure, pieces)
    topic = result.topics[0]

    assert "needs_review" in topic.flags
    huge = next(sub for sub in topic.subtopics if sub.name == "Huge")
    assert "needs_split" in huge.flags
