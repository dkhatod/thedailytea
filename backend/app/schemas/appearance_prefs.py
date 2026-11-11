"""Closed, complete account appearance preference payload."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.appearance_prefs import AppearancePrefs, TimePreference


class AppearancePrefsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time_preference: TimePreference

    def to_prefs(self) -> AppearancePrefs:
        return AppearancePrefs(time_preference=self.time_preference)


class AppearancePrefsResponse(BaseModel):
    user_id: UUID
    write_token: str
    saved: bool
    preferences: AppearancePrefsPayload
