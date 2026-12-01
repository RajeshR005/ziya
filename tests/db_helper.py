import os
import tempfile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure test-only secrets are present before importing app modules
os.environ.setdefault("SECRET_KEY", "test-only-secret-key-not-for-production-use-32bytes")
os.environ.setdefault("ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
os.environ.setdefault("BASE_API_URL", "http://testserver/ziya")

from app.db.base import Base  # noqa: E402
from app.deps import get_db  # noqa: E402
from main import app  # noqa: E402


class ManagedTestEngine:
    """Wrap SQLAlchemy engine and remove temporary SQLite file on dispose."""

    def __init__(self, engine, db_path: str):
        self._engine = engine
        self._db_path = db_path

    def dispose(self):
        self._engine.dispose()
        if os.path.exists(self._db_path):
            try:
                os.remove(self._db_path)
            except OSError:
                pass


def create_test_session_factory():
    """Create an isolated temporary SQLite file engine supporting concurrent threads."""
    fd, db_path = tempfile.mkstemp(prefix="ziya_test_", suffix=".db")
    os.close(fd)
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return ManagedTestEngine(engine, db_path), TestingSessionLocal


def override_app_db(TestingSessionLocal):
    """Override FastAPI get_db dependency to use the isolated test session."""
    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return _override_get_db
