import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class Settings:
    def __init__(self) -> None:
        self.data_dir = Path(os.getenv("ESTUDIA_DATA_DIR", "data"))
        self.max_upload_mb = int(os.getenv("ESTUDIA_MAX_UPLOAD_MB", "20"))
        self.gemini_default_model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
        self.gemini_default_fallback_model = os.getenv("GEMINI_FALLBACK_MODEL") or None
        self.gemini_model = self.gemini_default_model
        self.gemini_fallback_model = self.gemini_default_fallback_model
        self.gemini_max_attempts = max(1, int(os.getenv("GEMINI_MAX_ATTEMPTS", "3")))
        self.gemini_retry_base_seconds = max(0.1, float(os.getenv("GEMINI_RETRY_BASE_SECONDS", "1")))
        self.gemini_quota_retry_base_seconds = max(1.0, float(os.getenv("GEMINI_QUOTA_RETRY_BASE_SECONDS", "30")))
        self.env_api_key = os.getenv("GEMINI_API_KEY") or None

        self.min_words = int(os.getenv("MIN_WORDS", "120"))
        self.target_words = int(os.getenv("TARGET_WORDS", "900"))
        self.max_words = int(os.getenv("MAX_WORDS", "1800"))
        self.subtopic_min_words = int(os.getenv("SUBTOPIC_MIN_WORDS", "150"))
        self.subtopic_max_words = int(os.getenv("SUBTOPIC_MAX_WORDS", "2500"))
        self.batch_pieces = int(os.getenv("BATCH_PIECES", "60"))
        self.preview_chars = int(os.getenv("PREVIEW_CHARS", "300"))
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
