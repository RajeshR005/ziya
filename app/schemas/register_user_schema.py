from datetime import date
from pydantic import BaseModel, EmailStr, field_validator


class reg_user(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date
    email: EmailStr
    password: str
    confirm_password: str
    phone_number: str

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_non_empty_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be empty")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("phone_number")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        return value.strip()
