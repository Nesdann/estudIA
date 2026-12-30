from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

settings.data_dir.mkdir(parents=True, exist_ok=True)
settings.upload_dir.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    f"sqlite:///{settings.db_path}", connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from . import models  # noqa: F401  (registers the tables)

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)

    with engine.begin() as conn:
        existing = {
            row[1]
            for row in conn.exec_driver_sql("PRAGMA table_info(knowledge_concept)").fetchall()
        }
        migrations = {
            "canonical_id": "INTEGER",
            "subtopic_id": "INTEGER",
            "status": "VARCHAR(16) NOT NULL DEFAULT 'unclassified'",
            "confidence": "VARCHAR(16) NOT NULL DEFAULT 'low'",
        }
        for column, column_type in migrations.items():
            if column not in existing:
                conn.exec_driver_sql(
                    f"ALTER TABLE knowledge_concept ADD COLUMN {column} {column_type}"
                )

        subject_columns = {
            row[1]
            for row in conn.exec_driver_sql("PRAGMA table_info(subject)").fetchall()
        }
        if "confirmation" not in subject_columns:
            conn.exec_driver_sql("ALTER TABLE subject ADD COLUMN confirmation VARCHAR(255)")
        if "teacher_emphasis" not in subject_columns:
            conn.exec_driver_sql("ALTER TABLE subject ADD COLUMN teacher_emphasis TEXT")

        topic_columns = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(topic)").fetchall()
        }
        if "exam_evidence" not in topic_columns:
            conn.exec_driver_sql(
                "ALTER TABLE topic ADD COLUMN exam_evidence JSON NOT NULL DEFAULT '[]'"
            )

        for table in ("question_occurrence", "question_frequency"):
            columns = {
                row[1]
                for row in conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
            }
            if "topic_weights" not in columns:
                conn.exec_driver_sql(
                    f"ALTER TABLE {table} ADD COLUMN topic_weights JSON NOT NULL DEFAULT '{{}}'"
                )
            if table == "question_frequency" and "score_breakdown" not in columns:
                conn.exec_driver_sql(
                    "ALTER TABLE question_frequency ADD COLUMN score_breakdown JSON NOT NULL DEFAULT '{}'"
                )
            if table == "question_occurrence" and "evidence_question_ids" not in columns:
                conn.exec_driver_sql(
                    "ALTER TABLE question_occurrence ADD COLUMN evidence_question_ids JSON NOT NULL DEFAULT '[]'"
                )

        try:
            conn.exec_driver_sql(
                "CREATE VIRTUAL TABLE IF NOT EXISTS piece_fts "
                "USING fts5(heading_path, text, content='piece', content_rowid='id')"
            )
            conn.exec_driver_sql(
                "CREATE TRIGGER IF NOT EXISTS piece_fts_insert AFTER INSERT ON piece BEGIN "
                "INSERT INTO piece_fts(rowid, heading_path, text) "
                "VALUES (new.id, new.heading_path, new.text); END"
            )
            conn.exec_driver_sql(
                "CREATE TRIGGER IF NOT EXISTS piece_fts_delete AFTER DELETE ON piece BEGIN "
                "INSERT INTO piece_fts(piece_fts, rowid, heading_path, text) "
                "VALUES ('delete', old.id, old.heading_path, old.text); END"
            )
            conn.exec_driver_sql(
                "CREATE TRIGGER IF NOT EXISTS piece_fts_update AFTER UPDATE ON piece BEGIN "
                "INSERT INTO piece_fts(piece_fts, rowid, heading_path, text) "
                "VALUES ('delete', old.id, old.heading_path, old.text); "
                "INSERT INTO piece_fts(rowid, heading_path, text) "
                "VALUES (new.id, new.heading_path, new.text); END"
            )
        except Exception as exc:
            raise RuntimeError("SQLite FTS5 is not available; piece search cannot start.") from exc


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
