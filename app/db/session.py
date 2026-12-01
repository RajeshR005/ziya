import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

db_url = os.getenv("DATABASE_URL")

engine = (
    create_engine(
        db_url,
        pool_pre_ping=True,
        pool_recycle=1800,
    )
    if db_url
    else None
)

_SessionFactory = (
    sessionmaker(autocommit=False, autoflush=False, bind=engine)
    if engine is not None
    else None
)


def SessionLocal():
    """Create a new database session or raise if DATABASE_URL is not configured."""
    if _SessionFactory is None:
        raise RuntimeError("DATABASE_URL environment variable is not configured")
    return _SessionFactory()
