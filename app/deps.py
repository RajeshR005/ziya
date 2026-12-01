import os
from datetime import datetime, timedelta, timezone
from typing import Generator, Optional

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import User

load_dotenv()

oauth2_schema = OAuth2PasswordBearer(tokenUrl="ziya/login")

DEFAULT_ALGORITHM = "HS256"
DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES = 60


def _get_secret_key() -> str:
    secret_key = os.getenv("SECRET_KEY")
    if not secret_key:
        raise RuntimeError("SECRET_KEY environment variable is not configured")
    return secret_key


def _get_algorithm() -> str:
    return os.getenv("ALGORITHM") or DEFAULT_ALGORITHM


def _get_expire_minutes() -> int:
    raw = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")
    if not raw:
        return DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES
    try:
        minutes = int(raw)
        return minutes if minutes > 0 else DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES
    except ValueError:
        return DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy database session and close it on exit."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_jwt_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT token containing an explicit expiration claim."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=_get_expire_minutes()))
    to_encode.update({"iat": now, "exp": expire})
    return jwt.encode(to_encode, _get_secret_key(), algorithm=_get_algorithm())


def verify_jwt_token(token: str, credentials_exception: HTTPException) -> int:
    """Decode and validate a JWT token, returning the authenticated user_id."""
    if not token or not isinstance(token, str):
        raise credentials_exception
    try:
        secret_key = _get_secret_key()
        algorithm = _get_algorithm()
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        user_id = payload.get("user_id")
        if user_id is None or not isinstance(user_id, int):
            raise credentials_exception
        return user_id
    except (JWTError, RuntimeError):
        raise credentials_exception


def get_verified_user_from_token(token: str, db: Session) -> User:
    """Validate a JWT token and return the corresponding active User record."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_id = verify_jwt_token(token, credentials_exception)
    user_data = db.query(User).filter(User.id == user_id).first()
    if not user_data or (user_data.status is not None and user_data.status != 1):
        raise credentials_exception
    return user_data


def get_current_user(
    token: str = Depends(oauth2_schema),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency returning the authenticated and active current user."""
    return get_verified_user_from_token(token, db)
