from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Subject
from ..schemas import SubjectIn, SubjectOut, TeacherEmphasisIn, TeacherEmphasisOut
from ..services import storage

router = APIRouter(prefix="/subjects", tags=["subjects"])


def _get_or_404(db: Session, subject_id: int) -> Subject:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(404, "Subject not found.")
    return subject


def _ensure_unique(db: Session, name: str, ignore_id: int | None = None) -> None:
    stmt = select(Subject).where(func.lower(Subject.name) == name.lower())
    existing = db.scalars(stmt).first()
    if existing and existing.id != ignore_id:
        raise HTTPException(409, "A subject with that name already exists.")


@router.post("", response_model=SubjectOut, status_code=201)
def create_subject(body: SubjectIn, db: Session = Depends(get_db)):
    _ensure_unique(db, body.name)
    subject = Subject(name=body.name, confirmation=body.confirmation)
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return subject


@router.get("", response_model=list[SubjectOut])
def list_subjects(db: Session = Depends(get_db)):
    return db.scalars(select(Subject).order_by(Subject.name)).all()


@router.patch("/{subject_id}", response_model=SubjectOut)
def rename_subject(subject_id: int, body: SubjectIn, db: Session = Depends(get_db)):
    subject = _get_or_404(db, subject_id)
    _ensure_unique(db, body.name, ignore_id=subject.id)
    subject.name = body.name
    if body.confirmation is not None:
        subject.confirmation = body.confirmation
    db.commit()
    db.refresh(subject)
    return subject


@router.put("/{subject_id}", status_code=204)
def update_subject_put(subject_id: int, body: SubjectIn, db: Session = Depends(get_db)):
    rename_subject(subject_id, body, db)
    return Response(status_code=204)


@router.delete("/{subject_id}", status_code=204)
def delete_subject(subject_id: int, db: Session = Depends(get_db)):
    subject = _get_or_404(db, subject_id)
    for f in subject.files:
        storage.delete(f.stored_name)
    db.delete(subject)  # cascades to its files
    db.commit()
    return Response(status_code=204)


@router.get("/{subject_id}", response_model=SubjectOut)
def get_subject(subject_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, subject_id)


@router.get("/{subject_id}/teacher-emphasis", response_model=TeacherEmphasisOut)
def get_teacher_emphasis(subject_id: int, db: Session = Depends(get_db)):
    subject = _get_or_404(db, subject_id)
    return {"text": subject.teacher_emphasis or ""}


@router.put("/{subject_id}/teacher-emphasis", response_model=TeacherEmphasisOut)
def save_teacher_emphasis(
    subject_id: int, body: TeacherEmphasisIn, db: Session = Depends(get_db)
):
    subject = _get_or_404(db, subject_id)
    subject.teacher_emphasis = body.text or None
    db.commit()
    return {"text": subject.teacher_emphasis or ""}


@router.get("/{subject_id}/menu")
def get_subject_menu(subject_id: int, db: Session = Depends(get_db)):
    subject = _get_or_404(db, subject_id)
    return {"subject_id": subject.id, "name": subject.name, "actions": ["create", "rename", "delete"], "Delete Subject": True}


@router.get("/{subject_id}/delete-dialog")
def get_subject_delete_dialog(subject_id: int, db: Session = Depends(get_db)):
    subject = _get_or_404(db, subject_id)
    return {"title": "Eliminar asignatura", "message": f"Se borrarán “{subject.name}”, sus materiales y sus exámenes.", "Are you sure you want to delete": True, "Delete Subject": True}
