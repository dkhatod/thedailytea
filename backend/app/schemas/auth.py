"""Auth request and response wire shapes."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    password: SecretStr
    timezone: str | None = Field(default=None, max_length=64)


class SignupResponse(BaseModel):
    id: uuid.UUID
    username: str
    timezone: str
    role: str
    onboarded: bool


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    password: SecretStr = Field(max_length=1024)


class LoginResponse(BaseModel):
    id: uuid.UUID
    username: str
    timezone: str
    role: str
    onboarded: bool
