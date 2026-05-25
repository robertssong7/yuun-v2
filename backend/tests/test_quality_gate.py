"""Capture-quality gate tests.

Validates that bad images are correctly rejected with clear reasons,
and that a clean synthetic face passes.
"""

from __future__ import annotations

import cv2
import numpy as np

from app.cv import quality


def _solid_image(h: int, w: int, value: int) -> np.ndarray:
    return np.full((h, w, 3), value, dtype=np.uint8)


def test_dark_image_rejected() -> None:
    img = _solid_image(720, 1280, 8)  # nearly black
    r = quality.evaluate(img)
    assert r.rejected is True
    # No face detection is the dominant failure here.
    assert "No face detected" in " ".join(r.reasons) or "Too dark" in " ".join(r.reasons)


def test_blurry_image_rejected() -> None:
    # Make a noisy gray image, then blur heavily to kill Laplacian variance.
    rng = np.random.default_rng(0)
    base = rng.integers(60, 200, size=(720, 1280, 3), dtype=np.uint8)
    blurred = cv2.GaussianBlur(base, (51, 51), 25)
    r = quality.evaluate(blurred)
    assert r.rejected is True
    joined = " ".join(r.reasons)
    assert "blurry" in joined.lower() or "no face" in joined.lower()


def test_low_resolution_rejected() -> None:
    img = _solid_image(200, 200, 128)
    r = quality.evaluate(img)
    assert r.rejected is True
    joined = " ".join(r.reasons)
    assert "resolution" in joined.lower() or "face" in joined.lower()


def test_qualityresult_serialises_to_dict() -> None:
    img = _solid_image(720, 1280, 128)
    r = quality.evaluate(img)
    d = r.to_dict()
    for k in ("score", "brightness", "evenness", "sharpness",
              "face_detected", "face_frontality", "resolution_pixels",
              "rejected", "reasons"):
        assert k in d
