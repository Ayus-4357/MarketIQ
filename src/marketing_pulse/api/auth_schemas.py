"""Pydantic v2 request and response schemas for authentication endpoints."""

from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator

from marketing_pulse.api.auth_security import validate_password_strength


class SignupRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        return validate_password_strength(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return validate_password_strength(v)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("token")
    @classmethod
    def trim_token(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 16:
            raise ValueError("Invalid reset token format.")
        return cleaned

    @field_validator("new_password")
    @classmethod
    def check_reset_password(cls, v: str) -> str:
        return validate_password_strength(v)


class UserProfile(BaseModel):
    user_id: int
    full_name: str
    email: EmailStr
    role: str
    created_at: datetime


class AuthSessionResponse(BaseModel):
    message: str
    expires_in: int
    user: UserProfile


class MessageResponse(BaseModel):
    message: str
