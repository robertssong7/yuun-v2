"""Pilot-token bearer auth.

Single-user pilot: anyone holding PILOT_ACCESS_TOKEN can use the app.
Token is sent in the `Authorization: Bearer <token>` header on every API
call (the frontend reads it from NEXT_PUBLIC_PILOT_ACCESS_TOKEN after the
user pastes it on the gate screen).
"""

from __future__ import annotations

from fastapi import Header, HTTPException, status

from .config import SETTINGS


def require_pilot_token(authorization: str | None = Header(default=None)) -> str:
    expected = SETTINGS.pilot_access_token
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="server has no PILOT_ACCESS_TOKEN configured",
        )
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    if token != expected:
        raise HTTPException(status_code=401, detail="invalid pilot token")
    return token
