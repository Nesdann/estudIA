from fastapi import (
    APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import FileKind, FileStatus, StoredFile, Subject
from ..schemas import FileDetail, FileOut, RejectedFile, UploadResult
from ..services import storage
from ..services.processing import process_file

router = APIRouter(tags=["files"])


def _subject_or_404(db: Session, subject_id: int) -> Subject:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(404, "Subject not found.")
    return subject


def _file_or_404(db: Session, file_id: int) -> StoredFile:
    f = db.get(StoredFile, file_id)
    if f is None:
        raise HTTPException(404, "File not found.")
    return f


@router.post(
    "/subjects/{subject_id}/files", response_model=UploadResult, status_code=201
)
async def upload_files(
    subject_id: int,
    kind: FileKind,  # query param: material | exam  (UC-02 / UC-03)
    background: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    _subject_or_404(db, subject_id)
    accepted: list[StoredFile] = []
    rejected: list[RejectedFile] = []

    for upload in files:
        name = upload.filename or "unnamed"
        # read one byte more than the limit to detect oversized files
        content = await upload.read(settings.max_upload_bytes + 1)
        try:
            mime = storage.detect_mime(name, content)
        except storage.InvalidFile as e:
            rejected.append(RejectedFile(filename=name, reason=str(e)))
            continue

        digest = storage.sha256(content)
        duplicate = db.scalars(
            select(StoredFile).where(
                StoredFile.subject_id == subject_id, StoredFile.sha256 == digest
            )
        ).first()
        if duplicate:
            rejected.append(
                RejectedFile(
                    filename=name,
                    reason=f"Already uploaded in this subject as '{duplicate.original_name}'.",
                )
            )
            continue

        record = StoredFile(
            subject_id=subject_id,
            original_name=name[:255],
            stored_name=storage.save(content, name),
            sha256=digest,
            kind=kind.value,
            mime_type=mime,
            size_bytes=len(content),
            status=FileStatus.pending.value,
        )
        db.add(record)
        accepted.append(record)

    db.commit()
    for record in accepted:
        db.refresh(record)
        background.add_task(process_file, record.id)  # UC-04 in the background
    return UploadResult(accepted=accepted, rejected=rejected)


@router.get("/subjects/{subject_id}/files", response_model=list[FileOut])
def list_files(
    subject_id: int,
    kind: FileKind | None = None,
    db: Session = Depends(get_db),
):
    _subject_or_404(db, subject_id)
    stmt = select(StoredFile).where(StoredFile.subject_id == subject_id)
    if kind:
        stmt = stmt.where(StoredFile.kind == kind.value)
    return db.scalars(stmt.order_by(StoredFile.created_at.desc())).all()


@router.get("/files/{file_id}", response_model=FileDetail)
def get_file(file_id: int, db: Session = Depends(get_db)):
    return _file_or_404(db, file_id)


@router.post("/files/{file_id}/retry", response_model=FileOut, status_code=202)
def retry_file(file_id: int, background: BackgroundTasks, db: Session = Depends(get_db)):
    f = _file_or_404(db, file_id)
    if f.status == FileStatus.processed.value:
        raise HTTPException(409, "The file is already processed.")
    f.status = FileStatus.pending.value
    f.error = None
    db.commit()
    db.refresh(f)
    background.add_task(process_file, f.id)
    return f


@router.delete("/files/{file_id}", status_code=204)
def delete_file(file_id: int, db: Session = Depends(get_db)):
    f = _file_or_404(db, file_id)
    storage.delete(f.stored_name)
    db.delete(f)
    db.commit()
    return Response(status_code=204)
