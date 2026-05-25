"""Profile endpoints — get / upsert the single pilot user."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import require_pilot_token
from .. import db

router = APIRouter(prefix="/api/me", tags=["me"])


class ProfileIn(BaseModel):
    display_name: Optional[str] = None
    fitzpatrick_band: Optional[str] = None
    age_band: Optional[str] = None
    gender_presentation: Optional[str] = None
    onboarding_complete: Optional[bool] = None


@router.get("")
def get_me(_token: str = Depends(require_pilot_token)) -> dict:
    return {"user": db.get_pilot_user()}


@router.post("")
def upsert_me(profile: ProfileIn,
              _token: str = Depends(require_pilot_token)) -> dict:
    user = db.upsert_pilot_user(profile.model_dump(exclude_unset=True))
    return {"user": user}
