"""Atomic build orchestration for the study-material bank."""

import hashlib
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import BankBuild, BankSubtopic, BankTopic, FileStatus, Piece, StoredFile, Subject
from .api_key import get_api_key
from .bank_split import split_markdown
from .bank_structure import PieceInput, normalize_structure, propose_structure


def _now():
    return datetime.now(timezone.utc)


def source_hash(db: Session, subject_id: int) -> str:
    files = db.scalars(
        select(StoredFile)
        .where(
            StoredFile.subject_id == subject_id,
            StoredFile.kind == "material",
            StoredFile.status == FileStatus.processed.value,
        )
        .order_by(StoredFile.created_at, StoredFile.id)
    ).all()
    digest = hashlib.sha256()
    for file in files:
        digest.update(file.sha256.encode("utf-8"))
    return digest.hexdigest()


def _last_done(db: Session, subject_id: int) -> BankBuild | None:
    return db.scalars(
        select(BankBuild)
        .where(BankBuild.subject_id == subject_id, BankBuild.status == "done")
        .order_by(BankBuild.finished_at.desc(), BankBuild.id.desc())
    ).first()


def bank_is_stale(db: Session, subject_id: int) -> bool:
    build = _last_done(db, subject_id)
    if build is None:
        return True
    return build.source_hash != source_hash(db, subject_id)


def run_bank_build(subject_id: int, build_id: int) -> None:
    from ..db import SessionLocal
    with SessionLocal() as db:
        build_bank(db, subject_id, build_id)


def build_bank(db: Session, subject_id: int, build_id: int) -> None:
    build = db.get(BankBuild, build_id)
    if build is None:
        return

    try:
        files = db.scalars(
            select(StoredFile)
            .where(
                StoredFile.subject_id == subject_id,
                StoredFile.kind == "material",
                StoredFile.status == FileStatus.processed.value,
            )
            .order_by(StoredFile.created_at, StoredFile.id)
        ).all()

        if not files:
            raise ValueError("No processed study material is available.")

        drafts: list[tuple[StoredFile, object]] = []
        warnings: list[str] = []
        position = 0
        for file in files:
            split, split_warnings = split_markdown(file.extracted_text or "", file.original_name)
            warnings.extend(split_warnings)
            for draft in split:
                draft.position = position
                position += 1
                drafts.append((file, draft))

        not_ready = db.scalars(
            select(StoredFile).where(
                StoredFile.subject_id == subject_id,
                StoredFile.kind == "material",
                StoredFile.status != FileStatus.processed.value,
            )
        ).all()
        if not_ready:
            warnings.append(f"{len(not_ready)} file(s) that are not processed yet were ignored.")

        build.source_hash = source_hash(db, subject_id)
        piece_inputs = [
            PieceInput(
                id=i + 1,
                heading_path=draft.heading_path,
                words=draft.word_count,
                preview=draft.text,
            )
            for i, (_, draft) in enumerate(drafts)
        ]

        key = get_api_key(db)
        proposed, fallback_used, fallback_reason = propose_structure(key, piece_inputs)
        if fallback_used:
            warnings.append("Built from headings only (Gemini was not used)")
            if fallback_reason:
                warnings.append(f"Gemini fallback reason: {fallback_reason[:300]}")
        normalized = normalize_structure(proposed, piece_inputs)
        warnings.extend(normalized.warnings)

        temp_to_real: dict[int, Piece] = {}
        db.execute(delete(Piece).where(Piece.subject_id == subject_id))
        db.execute(delete(BankTopic).where(BankTopic.subject_id == subject_id))

        topic_objects: dict[str, BankTopic] = {}
        subtopic_objects: dict[str, BankSubtopic] = {}

        for topic_position, topic in enumerate(normalized.topics):
            topic_row = BankTopic(
                subject_id=subject_id,
                name=topic.name[:60],
                description=topic.description,
                position=topic_position,
                origin="auto",
                flags=topic.flags,
            )
            db.add(topic_row)
            db.flush()

            for sub_position, subtopic in enumerate(topic.subtopics):
                sub_row = BankSubtopic(
                    topic_id=topic_row.id,
                    name=subtopic.name[:60],
                    position=sub_position,
                    origin="auto",
                    flags=subtopic.flags,
                )
                db.add(sub_row)
                db.flush()

                subtopic_objects[subtopic.name] = sub_row
                for piece_id in subtopic.piece_ids:
                    temp_to_real[piece_id] = sub_row

        for temp_id, sub_row in temp_to_real.items():
            file, draft = drafts[temp_id - 1]
            db.add(Piece(
                subject_id=subject_id,
                file_id=file.id,
                subtopic_id=sub_row.id,
                position=draft.position,
                part=draft.part,
                heading_path=draft.heading_path,
                text=draft.text,
                word_count=draft.word_count,
                start_offset=draft.start_offset,
                content_hash=draft.content_hash,
                origin="auto",
            ))

        build.status = "done"
        build.fallback_used = fallback_used
        build.warnings = list(dict.fromkeys(warnings))
        build.error = None
        build.finished_at = _now()
        db.commit()
    except Exception as exc:
        db.rollback()
        build = db.get(BankBuild, build_id)
        if build is not None:
            build.status = "failed"
            build.error = str(exc)[:500]
            build.finished_at = _now()
            db.commit()
