"""Account wire shapes."""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator


class AccountResponse(BaseModel):
    id: uuid.UUID
    username: str
    timezone: str
    role: str
    onboarded: bool
    avatar_url: str | None


class AccountUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str | None = Field(default=None, max_length=256)
    timezone: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def reject_null(self) -> AccountUpdate:
        if any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("supplied fields must not be null")
        return self


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(max_length=1024)
    new_password: SecretStr = Field(max_length=1024)
