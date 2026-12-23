import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self) -> None:
        self.data_dir = Path(os.getenv("ESTUDIA_DATA_DIR", "data"))
        self.max_upload_mb = int(os.getenv("ESTUDIA_MAX_UPLOAD_MB", "20"))
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
        self.env_api_key = os.getenv("GEMINI_API_KEY") or None

        self.min_words = int(os.getenv("MIN_WORDS", "120"))
        self.target_words = int(os.getenv("TARGET_WORDS", "900"))
        self.max_words = int(os.getenv("MAX_WORDS", "1800"))
        self.subtopic_min_words = int(os.getenv("SUBTOPIC_MIN_WORDS", "150"))
        self.subtopic_max_words = int(os.getenv("SUBTOPIC_MAX_WORDS", "2500"))
        self.batch_pieces = int(os.getenv("BATCH_PIECES", "60"))
        self.preview_chars = int(os.getenv("PREVIEW_CHARS", "300"))
        self.recency_weights = [
            float(value.strip())
            for value in os.getenv("RECENCY_WEIGHTS", "3,2,1,0.5").split(",")
            if value.strip()
        ]

    @property
    def upload_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "estudia.db"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
