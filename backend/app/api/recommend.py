"""LLM-driven wellness recommendation endpoint."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..auth import require_pilot_token
from ..recommend import generate_recommendation
from ..posture import find_forbidden


router = APIRouter(prefix="/api/recommend", tags=["recommend"])


class RecommendIn(BaseModel):
    capture_quality: int
    metrics: list[dict[str, Any]]


@router.post("")
def recommend(body: RecommendIn,
              _token: str = Depends(require_pilot_token)) -> dict:
    out = generate_recommendation(body.metrics, body.capture_quality)
    # Belt-and-braces: never let forbidden words reach the client.
    if find_forbidden(out["text"]):
        return {"text": "", "model": "fallback", "fallback": True,
                "error": "post_check_failed"}
    return out
