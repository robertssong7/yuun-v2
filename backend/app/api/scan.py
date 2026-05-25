"""POST /api/scan — run quality gate + metrics + recommendation on an upload.

If the quality gate rejects the frame, NO metrics are computed and the
response carries `rejected: true` with the per-axis reasons.
"""

from __future__ import annotations

import io

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image

from ..auth import require_pilot_token
from ..cv import quality, metrics as metric_engine
from ..cv.face_mesh import detect_face_mesh
from ..config import SETTINGS
from ..percentile import percentile_for
from ..recommend import generate_recommendation
from .. import db


router = APIRouter(prefix="/api/scan", tags=["scan"])


def _decode_upload(data: bytes) -> np.ndarray:
    """Decode raw image bytes (PNG/JPEG/HEIC-as-bytes) into BGR ndarray."""
    img = Image.open(io.BytesIO(data)).convert("RGB")
    arr = np.array(img)  # HxWx3 RGB
    return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)


@router.post("")
async def post_scan(image: UploadFile = File(...),
                    _token: str = Depends(require_pilot_token)) -> dict:
    raw = await image.read()
    if not raw:
        raise HTTPException(status_code=400, detail="empty image upload")
    try:
        bgr = _decode_upload(raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"cannot decode image: {exc}")

    q = quality.evaluate(bgr)
    user = db.get_pilot_user()
    if user is None:
        raise HTTPException(status_code=409,
                            detail="onboarding not complete — POST /api/me first")
    user_id = user["id"]

    # Always persist the session, even if rejected — the user wants to see why.
    session_id = db.create_session(user_id, q.to_dict())

    if q.rejected:
        return {
            "session_id": session_id,
            "rejected": True,
            "quality": q.to_dict(),
            "metrics": [],
            "recommendation": None,
        }

    face = detect_face_mesh(bgr)
    if face is None:
        return {
            "session_id": session_id,
            "rejected": True,
            "quality": q.to_dict(),
            "metrics": [],
            "recommendation": None,
        }

    results = metric_engine.run_all_metrics(bgr, face, q.score)
    # Fill percentile from reference population.
    fitz = user["fitzpatrick_band"] or "III"
    age_band = user["age_band"] or "26-35"
    metric_payload: list[dict] = []
    for r in results:
        if r.score is not None:
            r.percentile = percentile_for(SETTINGS.sqlite_path, r.key, r.score,
                                          fitz, age_band)
        metric_payload.append(r.to_dict())

    db.insert_metric_readings(session_id, metric_payload)

    rec = generate_recommendation(metric_payload, q.score)
    db.insert_recommendation(session_id, rec["text"], rec["model"])

    return {
        "session_id": session_id,
        "rejected": False,
        "quality": q.to_dict(),
        "metrics": metric_payload,
        "recommendation": rec,
    }
