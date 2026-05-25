"""Session list + detail + per-metric trend."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ..auth import require_pilot_token
from .. import db


router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.get("")
def list_sessions(_token: str = Depends(require_pilot_token)) -> dict:
    user = db.get_pilot_user()
    if user is None:
        return {"sessions": []}
    return {"sessions": db.list_sessions(user["id"])}


@router.get("/{session_id}")
def get_session(session_id: str,
                _token: str = Depends(require_pilot_token)) -> dict:
    out = db.get_session_detail(session_id)
    if out is None:
        raise HTTPException(status_code=404, detail="session not found")
    return out


@router.get("/trend/{metric_key}")
def get_trend(metric_key: str,
              _token: str = Depends(require_pilot_token)) -> dict:
    user = db.get_pilot_user()
    if user is None:
        return {"points": []}
    return {"points": db.metric_trend(user["id"], metric_key)}
