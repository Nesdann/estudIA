import enum
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class FileKind(str, enum.Enum):
    material = "material"
    exam = "exam"


class FileStatus(str, enum.Enum):
    pending = "pending"
    processed = "processed"
    failed = "failed"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Subject(Base):
    __tablename__ = "subject"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    confirmation: Mapped[str | None] = mapped_column(String(255), nullable=True, default=None)
    teacher_emphasis: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    files: Mapped[list["StoredFile"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    topics: Mapped[list["Topic"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    summaries: Mapped[list["Summary"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    exams: Mapped[list["Exam"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    bank_topics: Mapped[list["BankTopic"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    pieces: Mapped[list["Piece"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    bank_builds: Mapped[list["BankBuild"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    knowledge_concepts: Mapped[list["KnowledgeConcept"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    knowledge_answers: Mapped[list["KnowledgeAnswer"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )
    mock_exams: Mapped[list["MockExam"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan"
    )


class StoredFile(Base):
    __tablename__ = "file"
    __table_args__ = (UniqueConstraint("subject_id", "sha256"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id"))
    original_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(64))
    sha256: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    mime_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default=FileStatus.pending.value)
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    subject: Mapped[Subject] = relationship(back_populates="files")
    exam: Mapped["Exam | None"] = relationship(back_populates="file", uselist=False, cascade="all, delete-orphan")
    pieces: Mapped[list["Piece"]] = relationship(back_populates="file", cascade="all, delete-orphan")


class Setting(Base):
    __tablename__ = "setting"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class GeminiRequestAttempt(Base):
    """Persistent ledger for every outbound Gemini API attempt (UTC epoch µs)."""

    __tablename__ = "gemini_request_attempt"
    __table_args__ = (Index("ix_gemini_request_attempt_at_us", "requested_at_us"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    requested_at_us: Mapped[int] = mapped_column(Integer, nullable=False)


class Topic(Base):
    __tablename__ = "topic"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id"))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    importance: Mapped[int] = mapped_column(Integer)  # 1 (low) .. 5 (high)
    exam_frequency: Mapped[int] = mapped_column(Integer, default=0)  # old exams where it appears
    exam_evidence: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    subject: Mapped[Subject] = relationship(back_populates="topics")


class Summary(Base):
    __tablename__ = "summary"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id"))
    content: Mapped[str] = mapped_column(Text)  # Markdown
    topics_included: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    subject: Mapped[Subject] = relationship(back_populates="summaries")


class Exam(Base):
    __tablename__ = "exam"

    id: Mapped[int] = mapped_column(primary_key=True)
    file_id: Mapped[int] = mapped_column(ForeignKey("file.id"), unique=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id"))
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    questions: Mapped[list["ExamQuestion"]] = relationship(
        back_populates="exam", cascade="all, delete-orphan"
    )
    file: Mapped["StoredFile"] = relationship(back_populates="exam")
    subject: Mapped[Subject] = relationship(back_populates="exams")


class ExamQuestion(Base):
    __tablename__ = "exam_question"

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exam.id"))
    number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    text: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    confidence: Mapped[str] = mapped_column(String(16), default="medium")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    exam: Mapped[Exam] = relationship(back_populates="questions")
    answer: Mapped[KnowledgeAnswer | None] = relationship(back_populates="question", uselist=False, cascade="all, delete-orphan")


class BankTopic(Base):
    __tablename__ = "bank_topic"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(Text, default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    origin: Mapped[str] = mapped_column(String(16), default="auto")
    flags: Mapped[list] = mapped_column(JSON, default=list)

    subject: Mapped[Subject] = relationship(back_populates="bank_topics")
    subtopics: Mapped[list["BankSubtopic"]] = relationship(back_populates="topic", cascade="all, delete-orphan")


class BankSubtopic(Base):
    __tablename__ = "bank_subtopic"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("bank_topic.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(60))
    position: Mapped[int] = mapped_column(Integer, default=0)
    origin: Mapped[str] = mapped_column(String(16), default="auto")
    flags: Mapped[list] = mapped_column(JSON, default=list)

    topic: Mapped[BankTopic] = relationship(back_populates="subtopics")
    pieces: Mapped[list["Piece"]] = relationship(back_populates="subtopic")


class Piece(Base):
    __tablename__ = "piece"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    file_id: Mapped[int] = mapped_column(ForeignKey("file.id", ondelete="CASCADE"))
    subtopic_id: Mapped[int | None] = mapped_column(ForeignKey("bank_subtopic.id", ondelete="SET NULL"), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    part: Mapped[int] = mapped_column(Integer, default=1)
    heading_path: Mapped[str] = mapped_column(Text, default="")
    text: Mapped[str] = mapped_column(Text)
    word_count: Mapped[int] = mapped_column(Integer)
    start_offset: Mapped[int] = mapped_column(Integer, default=0)
    content_hash: Mapped[str] = mapped_column(String(64))
    origin: Mapped[str] = mapped_column(String(16), default="auto")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    subject: Mapped[Subject] = relationship(back_populates="pieces")
    file: Mapped[StoredFile] = relationship(back_populates="pieces")
    subtopic: Mapped[BankSubtopic | None] = relationship(back_populates="pieces")
    answer_evidence: Mapped[list["AnswerEvidence"]] = relationship(back_populates="piece", cascade="all, delete-orphan")


class BankBuild(Base):
    __tablename__ = "bank_build"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(16), default="running")
    source_hash: Mapped[str] = mapped_column(String(64), default="")
    fallback_used: Mapped[bool] = mapped_column(default=False)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    subject: Mapped[Subject] = relationship(back_populates="bank_builds")


class KnowledgeConcept(Base):
    __tablename__ = "knowledge_concept"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    origin: Mapped[str] = mapped_column(String(16), default="auto")
    canonical_id: Mapped[int | None] = mapped_column(ForeignKey("knowledge_concept.id", ondelete="SET NULL"), nullable=True)
    subtopic_id: Mapped[int | None] = mapped_column(ForeignKey("bank_subtopic.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="unclassified")
    confidence: Mapped[str] = mapped_column(String(16), default="low")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    subject: Mapped[Subject] = relationship(back_populates="knowledge_concepts")


class KnowledgeAnswer(Base):
    __tablename__ = "knowledge_answer"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_question.id", ondelete="CASCADE"), unique=True)
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="missing")
    confidence: Mapped[str] = mapped_column(String(16), default="low")
    concepts: Mapped[list] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    origin: Mapped[str] = mapped_column(String(16), default="auto")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    subject: Mapped[Subject] = relationship(back_populates="knowledge_answers")
    question: Mapped[ExamQuestion] = relationship(back_populates="answer")
    evidence: Mapped[list["AnswerEvidence"]] = relationship(back_populates="answer", cascade="all, delete-orphan")


class AnswerEvidence(Base):
    __tablename__ = "answer_evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("knowledge_answer.id", ondelete="CASCADE"))
    piece_id: Mapped[int] = mapped_column(ForeignKey("piece.id", ondelete="CASCADE"))
    excerpt: Mapped[str] = mapped_column(Text)

    answer: Mapped[KnowledgeAnswer] = relationship(back_populates="evidence")
    piece: Mapped[Piece] = relationship(back_populates="answer_evidence")


class KnowledgeAnswerConcept(Base):
    __tablename__ = "knowledge_answer_concept"

    answer_id: Mapped[int] = mapped_column(ForeignKey("knowledge_answer.id", ondelete="CASCADE"), primary_key=True)
    concept_id: Mapped[int] = mapped_column(ForeignKey("knowledge_concept.id", ondelete="CASCADE"), primary_key=True)


class QuestionRelation(Base):
    __tablename__ = "question_relation"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    source_question_id: Mapped[int] = mapped_column(ForeignKey("exam_question.id", ondelete="CASCADE"))
    target_question_id: Mapped[int] = mapped_column(ForeignKey("exam_question.id", ondelete="CASCADE"))
    relationship: Mapped[str] = mapped_column(String(16), default="related")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    confidence: Mapped[str] = mapped_column(String(16), default="low")
    method: Mapped[str] = mapped_column(String(16), default="local")
    score: Mapped[int] = mapped_column(Integer, default=0)
    reason: Mapped[str] = mapped_column(Text, default="")
    canonical_question_id: Mapped[int | None] = mapped_column(ForeignKey("exam_question.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QuestionOccurrence(Base):
    __tablename__ = "question_occurrence"
    __table_args__ = (UniqueConstraint("subject_id", "canonical_question_id", "exam_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    canonical_question_id: Mapped[int] = mapped_column(ForeignKey("exam_question.id", ondelete="CASCADE"))
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_question.id", ondelete="CASCADE"))
    exam_id: Mapped[int] = mapped_column(ForeignKey("exam.id", ondelete="CASCADE"))
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    evidence_question_ids: Mapped[list] = mapped_column(JSON, default=list)
    topic_weights: Mapped[dict] = mapped_column(JSON, default=dict)


class QuestionFrequency(Base):
    __tablename__ = "question_frequency"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    canonical_question_id: Mapped[int] = mapped_column(ForeignKey("exam_question.id", ondelete="CASCADE"), unique=True)
    known_frequency: Mapped[int] = mapped_column(Integer, default=0)
    unknown_frequency: Mapped[int] = mapped_column(Integer, default=0)
    year_counts: Mapped[list] = mapped_column(JSON, default=list)
    recency_weight: Mapped[float] = mapped_column(Float, default=0.0)
    final_weight: Mapped[float] = mapped_column(Float, default=0.0)
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    topic_weights: Mapped[dict] = mapped_column(JSON, default=dict)


class MockExam(Base):
    __tablename__ = "mock_exam"

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subject.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200), default="Examen simulacro")
    content: Mapped[str] = mapped_column(Text, default="")
    questions: Mapped[list] = mapped_column(JSON, default=list)
    question_count: Mapped[int] = mapped_column(Integer, default=10)
    question_types: Mapped[list] = mapped_column(JSON, default=list)
    topic_ids: Mapped[list] = mapped_column(JSON, default=list)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    subject: Mapped[Subject] = relationship(back_populates="mock_exams")
    attempts: Mapped[list["MockExamAttempt"]] = relationship(
        back_populates="mock_exam", cascade="all, delete-orphan"
    )
    question_reports: Mapped[list["MockExamQuestionReport"]] = relationship(
        back_populates="mock_exam", cascade="all, delete-orphan"
    )


class MockExamAttempt(Base):
    __tablename__ = "mock_exam_attempt"

    id: Mapped[int] = mapped_column(primary_key=True)
    mock_exam_id: Mapped[int] = mapped_column(ForeignKey("mock_exam.id", ondelete="CASCADE"))
    answers: Mapped[list] = mapped_column(JSON, default=list)
    evaluations: Mapped[list] = mapped_column(JSON, default=list)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="submitted")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mock_exam: Mapped[MockExam] = relationship(back_populates="attempts")


class MockExamQuestionReport(Base):
    __tablename__ = "mock_exam_question_report"

    id: Mapped[int] = mapped_column(primary_key=True)
    mock_exam_id: Mapped[int] = mapped_column(ForeignKey("mock_exam.id", ondelete="CASCADE"))
    question_number: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text, default="")
    original_answer: Mapped[str] = mapped_column(Text, default="")
    proposed_answer: Mapped[str] = mapped_column(Text, default="")
    proposed_explanation: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(24), default="unverified")
    verification_note: Mapped[str] = mapped_column(Text, default="")
    source_evidence: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(24), default="reported")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    mock_exam: Mapped[MockExam] = relationship(back_populates="question_reports")
