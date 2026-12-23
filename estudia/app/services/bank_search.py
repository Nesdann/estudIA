"""Sanitized FTS5 search for study-bank pieces."""

import re
import unicodedata
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass
class PieceHit:
    piece_id: int
    score: float
    snippet: str
    heading_path: str
    topic_name: str
    subtopic_name: str
    file_name: str


def sanitize_query(query: str) -> str:
    query = unicodedata.normalize("NFKC", query).casefold().strip()[:300]
    tokens = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
    tokens = tokens[:20]
    parts = []
    for token in tokens:
        token = token.replace('"', "")
        if not token:
            continue
        quoted = '"' + token + '"'
        if len(token) >= 5:
            quoted += "*"
        parts.append(quoted)
    return " OR ".join(parts)


def search_pieces(db: Session, subject_id: int, query: str, limit: int = 5, subtopic_id: int | None = None) -> list[PieceHit]:
    fts_query = sanitize_query(query)
    if not fts_query:
        return []

    clauses = ["p.subject_id = :subject_id"]
    params = {"subject_id": subject_id, "fts_query": fts_query, "limit": max(1, min(limit, 50))}
    if subtopic_id is not None:
        clauses.append("p.subtopic_id = :subtopic_id")
        params["subtopic_id"] = subtopic_id

    sql = text(f"""
        SELECT p.id,
               bm25(piece_fts, 3.0, 1.0) AS score,
               snippet(piece_fts, 1, '<b>', '</b>', '...', 200) AS snippet,
               p.heading_path,
               bt.name AS topic_name,
               bs.name AS subtopic_name,
               sf.original_name AS file_name
        FROM piece_fts
        JOIN piece p ON p.id = piece_fts.rowid
        LEFT JOIN bank_subtopic bs ON bs.id = p.subtopic_id
        LEFT JOIN bank_topic bt ON bt.id = bs.topic_id
        LEFT JOIN file sf ON sf.id = p.file_id
        WHERE piece_fts MATCH :fts_query
          AND {' AND '.join(clauses)}
        ORDER BY score ASC
        LIMIT :limit
    """)

    rows = db.execute(sql, params).all()
    return [PieceHit(
        piece_id=row.id,
        score=float(row.score),
        snippet=row.snippet,
        heading_path=row.heading_path,
        topic_name=row.topic_name or "Unclassified",
        subtopic_name=row.subtopic_name or "Unclassified",
        file_name=row.file_name or "",
    ) for row in rows]
