from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.config import settings


def _validate_password_strength(value: str) -> str:
    if len(value) < settings.password_min_length:
        raise ValueError(f"パスワードは{settings.password_min_length}文字以上で入力してください")
    if len(value) > settings.password_max_length:
        raise ValueError(f"パスワードは{settings.password_max_length}文字以下で入力してください")
    if value.strip() != value:
        raise ValueError("パスワードの先頭・末尾に空白は使用できません")
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("パスワードは英字と数字をそれぞれ1文字以上含めてください")
    return value


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)
    device_label: Optional[str] = Field(default=None, max_length=120)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)
    device_label: Optional[str] = Field(default=None, max_length=120)


class RefreshRequest(BaseModel):
    """リフレッシュトークンは Cookie 優先、無い場合のみ body を使用する。"""

    refresh_token: Optional[str] = None


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None
    all_devices: bool = False


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    session_id: uuid.UUID


class PasswordForgotRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=1)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=1)

    @field_validator("new_password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return _validate_password_strength(value)


class MessageResponse(BaseModel):
    message: str


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_label: Optional[str]
    user_agent: Optional[str]
    ip_address: Optional[str]
    created_at: datetime
    last_used_at: Optional[datetime]
    expires_at: datetime
    is_current: bool = False
