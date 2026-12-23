"""Study-material topic bank API."""

import unicodedata

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import BankBuild, BankSubtopic, BankTopic, Piece, StoredFile, Subject
from ..schemas import (
    BankBuildOut, BankOut, BankSubtopicOut, BankTopicOut, PieceHitOut, PieceMove,
    PieceOut, PieceSummaryOut, SubtopicCreate, SubtopicEdit, SubtopicMerge,
    TopicCreate, TopicEdit,
)
from ..services.bank_build import bank_is_stale, run_bank_build, source_hash
from ..services.bank_search import search_pieces
from ._common import subject_or_404

router = APIRouter(tags=["bank"])


def _fold(name: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", name.strip())
        if not unicodedata.combining(c)
    ).casefold()


def _last_build(db: Session, subject_id: int) -> BankBuild:
    build = db.scalars(
        select(BankBuild).where(BankBuild.subject_id == subject_id)
        .order_by(BankBuild.started_at.desc(), BankBuild.id.desc())
    ).first()
    if build is None:
        raise HTTPException(404, "No bank build exists for this subject.")
    return build


def _topic_or_404(db: Session, topic_id: int) -> BankTopic:
    topic = db.get(BankTopic, topic_id)
    if topic is None:
        raise HTTPException(404, "Bank topic not found.")
    return topic


def _subtopic_or_404(db: Session, subtopic_id: int) -> BankSubtopic:
    subtopic = db.get(BankSubtopic, subtopic_id)
    if subtopic is None:
        raise HTTPException(404, "Bank subtopic not found.")
    return subtopic


def _piece_or_404(db: Session, piece_id: int) -> Piece:
    piece = db.get(Piece, piece_id)
    if piece is None:
        raise HTTPException(404, "Piece not found.")
    return piece


@router.post("/subjects/{subject_id}/bank/build", status_code=202)
def start_bank_build(
    subject_id: int,
    confirm: bool = False,
    background: BackgroundTasks = None,
    db: Session = Depends(get_db),
):
    subject_or_404(db, subject_id)

    running = db.scalars(select(BankBuild).where(BankBuild.subject_id == subject_id, BankBuild.status == "running")).first()
    if running:
        raise HTTPException(409, "A bank build is already running.")

    processed = db.scalars(select(StoredFile).where(
        StoredFile.subject_id == subject_id,
        StoredFile.kind == "material",
        StoredFile.status == "processed",
    ).limit(1)).first()
    if processed is None:
        raise HTTPException(409, "There is no processed study material to build the bank.")

    manual_topic = db.scalars(select(BankTopic).where(BankTopic.subject_id == subject_id, BankTopic.origin == "manual")).first()
    manual_subtopic = db.scalars(select(BankSubtopic).join(BankTopic).where(BankTopic.subject_id == subject_id, BankSubtopic.origin == "manual")).first()
    manual_piece = db.scalars(select(Piece).where(Piece.subject_id == subject_id, Piece.origin == "manual")).first()
    if (manual_topic or manual_subtopic or manual_piece) and not confirm:
        raise HTTPException(409, "Manual edits exist; rebuild with confirm=true to discard them.")

    build = BankBuild(subject_id=subject_id, status="running", source_hash=source_hash(db, subject_id))
    db.add(build)
    db.commit()
    db.refresh(build)
    background.add_task(run_bank_build, subject_id, build.id)
    return {"build_id": build.id, "status": build.status}


@router.get("/subjects/{subject_id}/bank", response_model=BankOut)
def get_bank(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    build = _last_build(db, subject_id)

    topics = db.scalars(
        select(BankTopic).where(BankTopic.subject_id == subject_id).order_by(BankTopic.position, BankTopic.id)
    ).all()
    tree: list[BankTopicOut] = []
    for topic in topics:
        subtopics_out: list[BankSubtopicOut] = []
        subtopics = db.scalars(select(BankSubtopic).where(BankSubtopic.topic_id == topic.id).order_by(BankSubtopic.position, BankSubtopic.id)).all()
        for subtopic in subtopics:
            pieces = db.scalars(select(Piece).where(Piece.subtopic_id == subtopic.id)).all()
            subtopics_out.append(BankSubtopicOut(
                id=subtopic.id,
                name=subtopic.name,
                position=subtopic.position,
                piece_count=len(pieces),
                words=sum(piece.word_count for piece in pieces),
                flags=subtopic.flags,
            ))
        tree.append(BankTopicOut(
            id=topic.id,
            name=topic.name,
            description=topic.description,
            position=topic.position,
            flags=topic.flags,
            subtopics=subtopics_out,
        ))

    return BankOut(
        build=BankBuildOut(
            id=build.id,
            status=build.status,
            stale=bank_is_stale(db, subject_id),
            fallback_used=build.fallback_used,
            warnings=build.warnings,
            error=build.error,
        ),
        topics=tree,
    )


@router.get("/subjects/{subject_id}/bank/unassigned", response_model=list[PieceSummaryOut])
def unassigned(subject_id: int, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    pieces = db.scalars(select(Piece).where(Piece.subject_id == subject_id, Piece.subtopic_id.is_(None)).order_by(Piece.position)).all()
    return [PieceSummaryOut(
        id=p.id, subject_id=p.subject_id, file_id=p.file_id,
        subtopic_id=p.subtopic_id, position=p.position,
        heading_path=p.heading_path, word_count=p.word_count,
    ) for p in pieces]


@router.get("/pieces/{piece_id}", response_model=PieceOut)
def get_piece(piece_id: int, db: Session = Depends(get_db)):
    return _piece_or_404(db, piece_id)


@router.get("/subjects/{subject_id}/bank/search", response_model=list[PieceHitOut])
def search(subject_id: int, q: str = Query(default=""), limit: int = 5, subtopic_id: int | None = None, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    if not q.strip():
        raise HTTPException(422, "Search query cannot be empty.")
    hits = search_pieces(db, subject_id, q, limit, subtopic_id)
    return [PieceHitOut(**vars(hit)) for hit in hits]


@router.post("/subjects/{subject_id}/bank/topics", response_model=BankTopicOut, status_code=201)
def create_topic(subject_id: int, body: TopicCreate, db: Session = Depends(get_db)):
    subject_or_404(db, subject_id)
    for topic in db.scalars(select(BankTopic).where(BankTopic.subject_id == subject_id)).all():
        if _fold(topic.name) == _fold(body.name):
            raise HTTPException(409, "A bank topic with that name already exists.")
    position = db.scalar(select(__import__('sqlalchemy').func.max(BankTopic.position)).where(BankTopic.subject_id == subject_id))
    topic = BankTopic(subject_id=subject_id, name=body.name.strip()[:60], description="", position=(position or -1) + 1, origin="manual")
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return BankTopicOut(id=topic.id, name=topic.name, description=topic.description, position=topic.position, flags=topic.flags, subtopics=[])


@router.patch("/bank/topics/{topic_id}", response_model=BankTopicOut)
def edit_topic(topic_id: int, body: TopicEdit, db: Session = Depends(get_db)):
    topic = _topic_or_404(db, topic_id)
    if body.name is not None:
        for other in db.scalars(select(BankTopic).where(BankTopic.subject_id == topic.subject_id, BankTopic.id != topic.id)).all():
            if _fold(other.name) == _fold(body.name):
                raise HTTPException(409, "A bank topic with that name already exists.")
        topic.name = body.name.strip()[:60]
    if body.description is not None:
        topic.description = body.description
    if body.position is not None:
        topic.position = body.position
    topic.origin = "manual"
    db.commit()
    db.refresh(topic)
    return get_topic_response(db, topic)


def get_topic_response(db: Session, topic: BankTopic) -> BankTopicOut:
    subtopics = db.scalars(select(BankSubtopic).where(BankSubtopic.topic_id == topic.id).order_by(BankSubtopic.position)).all()
    out = []
    for sub in subtopics:
        pieces = db.scalars(select(Piece).where(Piece.subtopic_id == sub.id)).all()
        out.append(BankSubtopicOut(id=sub.id, name=sub.name, position=sub.position, piece_count=len(pieces), words=sum(p.word_count for p in pieces), flags=sub.flags))
    return BankTopicOut(id=topic.id, name=topic.name, description=topic.description, position=topic.position, flags=topic.flags, subtopics=out)


@router.delete("/bank/topics/{topic_id}", status_code=204)
def delete_topic(topic_id: int, db: Session = Depends(get_db)):
    topic = _topic_or_404(db, topic_id)
    db.delete(topic)
    db.commit()
    return Response(status_code=204)


@router.post("/bank/topics/{topic_id}/subtopics", response_model=BankSubtopicOut, status_code=201)
def create_subtopic(topic_id: int, body: SubtopicCreate, db: Session = Depends(get_db)):
    topic = _topic_or_404(db, topic_id)
    for sub in db.scalars(select(BankSubtopic).where(BankSubtopic.topic_id == topic_id)).all():
        if _fold(sub.name) == _fold(body.name):
            raise HTTPException(409, "A bank subtopic with that name already exists under this topic.")
    position = db.scalar(select(__import__('sqlalchemy').func.max(BankSubtopic.position)).where(BankSubtopic.topic_id == topic_id))
    sub = BankSubtopic(topic_id=topic_id, name=body.name.strip()[:60], position=(position or -1) + 1, origin="manual")
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return BankSubtopicOut(id=sub.id, name=sub.name, position=sub.position, piece_count=0, words=0, flags=[])


@router.patch("/bank/subtopics/{subtopic_id}", response_model=BankSubtopicOut)
def edit_subtopic(subtopic_id: int, body: SubtopicEdit, db: Session = Depends(get_db)):
    sub = _subtopic_or_404(db, subtopic_id)
    target_topic = sub.topic
    if body.topic_id is not None:
        target_topic = _topic_or_404(db, body.topic_id)
        if target_topic.subject_id != sub.topic.subject_id:
            raise HTTPException(404, "Target topic not found in this subject.")
        sub.topic_id = target_topic.id
    if body.name is not None:
        for other in db.scalars(select(BankSubtopic).where(BankSubtopic.topic_id == sub.topic_id, BankSubtopic.id != sub.id)).all():
            if _fold(other.name) == _fold(body.name):
                raise HTTPException(409, "A bank subtopic with that name already exists under this topic.")
        sub.name = body.name.strip()[:60]
    if body.position is not None:
        sub.position = body.position
    sub.origin = "manual"
    db.commit()
    db.refresh(sub)
    pieces = db.scalars(select(Piece).where(Piece.subtopic_id == sub.id)).all()
    return BankSubtopicOut(id=sub.id, name=sub.name, position=sub.position, piece_count=len(pieces), words=sum(p.word_count for p in pieces), flags=sub.flags)


@router.post("/bank/subtopics/{subtopic_id}/merge", status_code=204)
def merge_subtopic(subtopic_id: int, body: SubtopicMerge, db: Session = Depends(get_db)):
    source = _subtopic_or_404(db, subtopic_id)
    target = _subtopic_or_404(db, body.into_id)
    if source.topic.subject_id != target.topic.subject_id:
        raise HTTPException(404, "Target subtopic not found in this subject.")
    for piece in db.scalars(select(Piece).where(Piece.subtopic_id == source.id)).all():
        piece.subtopic_id = target.id
        piece.origin = "manual"
    target.origin = "manual"
    db.delete(source)
    db.commit()
    return Response(status_code=204)


@router.delete("/bank/subtopics/{subtopic_id}", status_code=204)
def delete_subtopic(subtopic_id: int, db: Session = Depends(get_db)):
    sub = _subtopic_or_404(db, subtopic_id)
    db.delete(sub)
    db.commit()
    return Response(status_code=204)


@router.patch("/pieces/{piece_id}", response_model=PieceOut)
def move_piece(piece_id: int, body: PieceMove, db: Session = Depends(get_db)):
    piece = _piece_or_404(db, piece_id)
    if body.subtopic_id is None:
        piece.subtopic_id = None
    else:
        sub = _subtopic_or_404(db, body.subtopic_id)
        if sub.topic.subject_id != piece.subject_id:
            raise HTTPException(404, "Subtopic not found in this subject.")
        piece.subtopic_id = sub.id
    piece.origin = "manual"
    db.commit()
    db.refresh(piece)
    return piece
