from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import User
from app.schemas.register_user_schema import reg_user
from app.utils import hash_password

router = APIRouter(tags=["Authentication"])


@router.post(
    "/user_registration",
    status_code=status.HTTP_201_CREATED,
    description="Register a new user",
)
def register_user(user_data: reg_user, db: Session = Depends(get_db)):
    normalized_email = str(user_data.email).strip().lower()
    user_exist = (
        db.query(User)
        .filter(func.lower(User.email) == normalized_email)
        .first()
    )
    if user_exist:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists. Please sign in.",
        )

    if user_data.password != user_data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    if len(user_data.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters long.",
        )

    if not user_data.phone_number.isdigit() or len(user_data.phone_number) != 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phone number must be a valid 10-digit number.",
        )

    payload = user_data.model_dump(exclude={"confirm_password"})
    payload["email"] = normalized_email
    payload["password"] = hash_password(user_data.password)

    new_user = User(**payload)
    try:
        db.add(new_user)
        db.flush()
        new_user.created_by = new_user.id
        new_user.modified_by = new_user.id
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists. Please sign in.",
        )

    return {
        "message": "User registered successfully",
        "user_id": new_user.id,
        "email": new_user.email,
    }
