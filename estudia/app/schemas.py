import math
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .models import FileKind, FileStatus


class SubjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    confirmation: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name cannot be empty.")
        return v


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    confirmation: str | None = None


class TeacherEmphasisIn(BaseModel):
    text: str = Field(default="", max_length=2000)

    @field_validator("text")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()


class TeacherEmphasisOut(BaseModel):
    text: str


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    original_name: str
    kind: FileKind
    mime_type: str
    size_bytes: int
    status: FileStatus
    error: str | None
    created_at: datetime


class FileDetail(FileOut):
    extracted_text: str | None


class RejectedFile(BaseModel):
    filename: str
    reason: str


class UploadResult(BaseModel):
    accepted: list[FileOut]
    rejected: list[RejectedFile]


class ApiKeyIn(BaseModel):
    api_key: str = Field(min_length=10, max_length=200)


class ApiKeyStatus(BaseModel):
    configured: bool
    masked: str | None = None
    source: str | None = None  # "env" or "database"


class GeminiModelConfig(BaseModel):
    model: str
    fallback_model: str | None = None
    source: str


class GeminiModelConfigIn(BaseModel):
    model: str = Field(min_length=1, max_length=120)
    fallback_model: str | None = Field(default=None, max_length=120)

    @field_validator("model")
    @classmethod
    def strip_model_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Model ID cannot be blank.")
        return value

    @field_validator("fallback_model")
    @classmethod
    def strip_fallback_model_name(cls, value: str | None) -> str | None:
        value = value.strip() if value else None
        return value or None


class QuestionScoreWeightsIn(BaseModel):
    recency_weight: float = Field(ge=0, le=100)
    frequency_weight: float = Field(ge=0, le=100)
    coverage_weight: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def weights_must_sum_to_100(self):
        total = self.recency_weight + self.frequency_weight + self.coverage_weight
        if not math.isclose(total, 100.0, abs_tol=0.001):
            raise ValueError("Los pesos de recencia, frecuencia y cobertura deben sumar 100.")
        return self


class QuestionScoreWeightsOut(QuestionScoreWeightsIn):
    source: str


class TopicExamEvidenceOut(BaseModel):
    exam_file_id: int
    exam_name: str
    quote: str


class TopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    importance: int
    exam_frequency: int
    exam_evidence: list[TopicExamEvidenceOut] = Field(default_factory=list)


class TopicsResult(BaseModel):
    topics: list[TopicOut]
    warnings: list[str]


class SummaryIn(BaseModel):
    topic_ids: list[int] | None = None  # None = all topics


class SummaryTopicQuestionOut(BaseModel):
    exam_name: str
    year: int | None = None
    question_number: str | None = None
    question: str
    evidence_quote: str


class SummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    content: str
    topics_included: list[str]
    created_at: datetime
    topic_questions: dict[str, list[SummaryTopicQuestionOut]] = Field(default_factory=dict)


class SummaryResult(BaseModel):
    summary: SummaryOut
    warnings: list[str]


class ExamQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    exam_id: int
    number: str | None
    text: str
    context: str
    status: str
    confidence: str


class ExamQuestionEdit(BaseModel):
    number: str | None = None
    text: str = Field(min_length=1)
    context: str = ""
    status: str = Field(default="confirmed", pattern="^(pending|confirmed|corrected)$")

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question text cannot be blank.")
        return v


class ExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_id: int
    subject_id: int
    name: str | None
    year: int | None
    status: str
    error: str | None
    questions: list[ExamQuestionOut] = []


class ExamEdit(BaseModel):
    name: str | None = None
    year: int | None = Field(default=None, ge=1900, le=2100)


class BankBuildOut(BaseModel):
    id: int
    status: str
    stale: bool = False
    fallback_used: bool
    warnings: list[str]
    error: str | None


class BankSubtopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    position: int
    piece_count: int = 0
    words: int = 0
    flags: list[str] = []


class BankTopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str
    position: int
    flags: list[str] = []
    subtopics: list[BankSubtopicOut] = []


class BankOut(BaseModel):
    build: BankBuildOut
    topics: list[BankTopicOut]


class PieceOut(BaseModel):
    id: int
    subject_id: int
    file_id: int
    subtopic_id: int | None
    position: int
    part: int
    heading_path: str
    text: str
    word_count: int
    start_offset: int
    content_hash: str
    origin: str


class PieceSummaryOut(BaseModel):
    id: int
    subject_id: int
    file_id: int
    subtopic_id: int | None
    position: int
    heading_path: str
    word_count: int


class PieceHitOut(BaseModel):
    piece_id: int
    score: float
    snippet: str
    heading_path: str
    topic_name: str
    subtopic_name: str
    file_name: str


class TopicCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class TopicEdit(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = None
    position: int | None = Field(default=None, ge=0)


class SubtopicCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)


class SubtopicEdit(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    topic_id: int | None = None
    position: int | None = Field(default=None, ge=0)


class SubtopicMerge(BaseModel):
    into_id: int


class PieceMove(BaseModel):
    subtopic_id: int | None = None


class AnswerEvidenceOut(BaseModel):
    id: int
    piece_id: int
    excerpt: str


class KnowledgeAnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    question_id: int
    content: str
    status: str
    confidence: str
    concepts: list[str]
    error: str | None
    origin: str
    evidence: list[AnswerEvidenceOut] = []


class KnowledgeAnswerEdit(BaseModel):
    content: str = Field(min_length=1)
    status: str = Field(pattern="^(verified|supported|missing)$")
    confidence: str = Field(pattern="^(high|medium|low)$")
    concepts: list[str] = []


class KnowledgeConceptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: int
    name: str
    description: str
    canonical_id: int | None
    subtopic_id: int | None
    status: str
    confidence: str
    origin: str


class KnowledgeConceptEdit(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    subtopic_id: int | None = None
    status: str = Field(default="classified", pattern="^(classified|needs_review|unclassified)$")
    confidence: str = Field(default="medium", pattern="^(high|medium|low)$")


class KnowledgeConceptMerge(BaseModel):
    into_id: int


class QuestionRelationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: int
    source_question_id: int
    target_question_id: int
    relationship: str
    status: str
    confidence: str
    method: str
    score: int
    reason: str
    canonical_question_id: int | None


class QuestionRelationEdit(BaseModel):
    relationship: str = Field(pattern="^(equivalent|related|different|uncertain)$")
    status: str = Field(pattern="^(pending|confirmed|rejected)$")
    confidence: str = Field(pattern="^(high|medium|low)$")
    canonical_question_id: int | None = None
    reason: str = ""


class QuestionYearCountOut(BaseModel):
    year: int
    count: int


class QuestionScoreComponentOut(BaseModel):
    value: float
    weight: float
    points: float
    numerator: float
    denominator: float


class QuestionFrequencyOut(BaseModel):
    canonical_question_id: int
    canonical_question: str
    known_frequency: int
    unknown_frequency: int
    year_counts: list[QuestionYearCountOut]
    recency_weight: float
    final_weight: float
    score_breakdown: dict[str, QuestionScoreComponentOut] = Field(default_factory=dict)
    topic_weights: dict[str, float] = Field(default_factory=dict)


class QuestionOccurrenceEvidenceOut(BaseModel):
    question_id: int
    number: str | None
    text: str
    context: str
    match_method: str
    match_score: int
    match_reason: str


class QuestionOccurrenceOut(BaseModel):
    canonical_question_id: int
    question_id: int
    exam_id: int
    year: int | None
    exam_name: str
    evidence: list[QuestionOccurrenceEvidenceOut] = Field(default_factory=list)
    topic_weights: dict[str, float] = Field(default_factory=dict)


class MockExamQuestionOut(BaseModel):
    number: int
    type: str
    topic: str = ""
    question: str
    options: list[str] = Field(default_factory=list)


class MockExamSourceEvidenceOut(BaseModel):
    file_name: str
    quote: str


class MockExamAnswerKeyQuestionOut(BaseModel):
    number: int
    question: str
    user_answer: str
    answer: str
    explanation: str = ""
    verification_status: str = "unverified"
    verification_note: str = ""
    source_evidence: list[MockExamSourceEvidenceOut] = Field(default_factory=list)
    answer_reported: bool = False


class MockExamAttemptIn(BaseModel):
    answers: list["MockExamAnswerIn"] = Field(min_length=1, max_length=100)

    @field_validator("answers")
    @classmethod
    def validate_answers(cls, answers: list["MockExamAnswerIn"]) -> list["MockExamAnswerIn"]:
        seen: set[int] = set()
        for item in answers:
            if item.number in seen:
                raise ValueError("Los números de pregunta deben ser únicos y positivos.")
            seen.add(item.number)
        return answers


class MockExamAnswerIn(BaseModel):
    number: int = Field(ge=1)
    response: str = Field(default="", max_length=10_000)

    @field_validator("response")
    @classmethod
    def strip_response(cls, value: str) -> str:
        return value.strip()


class MockExamAttemptSubmittedOut(BaseModel):
    attempt_id: int
    mock_exam_id: int
    status: str
    questions: list[MockExamAnswerKeyQuestionOut]


class MockExamEvaluationOut(BaseModel):
    number: int
    result: str
    score: int
    feedback: str
    strengths: list[str] = Field(default_factory=list)
    corrections: list[str] = Field(default_factory=list)


class MockExamGradeOut(BaseModel):
    attempt_id: int
    status: str
    score: float
    evaluations: list[MockExamEvaluationOut]


class MockExamQuestionReportIn(BaseModel):
    reason: str = Field(default="", max_length=1000)


class MockExamQuestionReportOut(BaseModel):
    report_id: int
    question_number: int
    status: str
    reason: str
    original_answer: str
    proposed_answer: str
    proposed_explanation: str
    verification_status: str
    verification_note: str
    source_evidence: list[MockExamSourceEvidenceOut] = Field(default_factory=list)


class MockExamIn(BaseModel):
    question_count: int = Field(default=10, ge=1, le=100)
    question_types: list[str] = Field(default_factory=lambda: ["short_answer", "development"])
    topic_ids: list[int] | None = None
    strictness: str = Field(default="estandar", pattern="^(leve|estandar|estricto)$")


class MockExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    title: str
    questions: list[MockExamQuestionOut] = Field(default_factory=list)
    question_count: int
    question_types: list[str]
    topic_ids: list[int]
    warnings: list[str]
    created_at: datetime


class MockExamResult(BaseModel):
    mock_exam: MockExamOut
    warnings: list[str]
