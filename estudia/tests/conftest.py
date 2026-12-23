import os
import shutil
import tempfile

# Must be set BEFORE importing the app, so tests use a temporary folder.
_tmp = tempfile.mkdtemp(prefix="estudia_test_")
os.environ["ESTUDIA_DATA_DIR"] = _tmp
os.environ.pop("GEMINI_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import Base, init_db  # noqa: E402
from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402

settings.env_api_key = None


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    shutil.rmtree(settings.upload_dir, ignore_errors=True)
    init_db()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def subject(client):
    return client.post("/subjects", json={"name": "Anatomy"}).json()
