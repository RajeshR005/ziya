from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.deps import create_jwt_token, get_db
from app.models import User
from app.utils import verify_password

router = APIRouter(tags=["Authentication"])


@router.post("/login", description="This Route is for User's Login")
def user_login(
    login_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    normalized_email = (login_data.username or "").strip().lower()
    check_user = (
        db.query(User)
        .filter(func.lower(User.email) == normalized_email)
        .first()
    )
    if not check_user or (check_user.status is not None and check_user.status != 1):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(login_data.password, check_user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_jwt_token(data={"user_id": check_user.id})
    return {"access_token": token, "token_type": "bearer"}
