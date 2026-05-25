"""Six-metric tests.

We bypass MediaPipe (model expects a real face) by constructing a
FaceMeshResult with synthetic landmarks on a synthetic face image.  This
exercises every metric function end-to-end and verifies it returns the
required shape: score / percentile / confidence / label.

We also assert no forbidden words appear in any metric label.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.cv import metrics
from app.cv.face_mesh import FaceMeshResult


FORBIDDEN_WORDS = (
    "diagnose", "diagnosis", "clinical", "clinically",
    "medical", "proven", "treat", "treats", "treatment",
    "detect disease",
)


def _synth_face_landmarks(img_h: int = 720, img_w: int = 1280) -> np.ndarray:
    """Build a plausible set of 468 FaceMesh landmark positions on the image.

    Coordinates are placed so that the FaceMesh-canonical index groups used
    by the metrics (eyes, nose, jawline, periorbital rings, etc.) point at
    sensible pixel locations.
    """
    cx, cy = img_w / 2, img_h / 2
    rng = np.random.default_rng(42)
    pts = np.tile(np.array([cx, cy]), (478, 1)).astype(np.float32)

    # Spread points roughly over a face oval.
    angles = np.linspace(0, 2 * np.pi, 468, endpoint=False)
    radii = 180.0 + rng.standard_normal(468) * 8.0
    pts[:468, 0] = cx + radii * np.cos(angles)
    pts[:468, 1] = cy + radii * np.sin(angles) * 1.25  # taller than wide

    # Pin the named landmarks where the metric functions expect them.
    pts[1]   = [cx, cy]                       # nose tip
    pts[33]  = [cx - 110, cy - 30]            # left eye outer
    pts[263] = [cx + 110, cy - 30]            # right eye outer
    pts[133] = [cx -  35, cy - 30]            # left eye inner
    pts[362] = [cx +  35, cy - 30]            # right eye inner
    pts[152] = [cx, cy + 180]                 # chin
    pts[10]  = [cx, cy - 180]                 # forehead top
    pts[234] = [cx - 200, cy + 30]            # left cheek
    pts[454] = [cx + 200, cy + 30]            # right cheek
    pts[61]  = [cx -  60, cy + 90]            # mouth left
    pts[291] = [cx +  60, cy + 90]            # mouth right

    return pts[:468]


@pytest.fixture
def synth_face() -> FaceMeshResult:
    img_h, img_w = 720, 1280
    pts = _synth_face_landmarks(img_h, img_w)
    return FaceMeshResult(
        landmarks_px=pts,
        bbox=(int(pts[:, 0].min()), int(pts[:, 1].min()),
              int(pts[:, 0].max()), int(pts[:, 1].max())),
        image_shape=(img_h, img_w),
    )


@pytest.fixture
def synth_image() -> np.ndarray:
    """A bland uniform-skin-tone image with a tiny bit of variation."""
    rng = np.random.default_rng(7)
    img = np.full((720, 1280, 3), [180, 165, 150], dtype=np.uint8)  # BGR skin-ish
    img = img + rng.integers(-8, 8, size=img.shape, dtype=np.int16).astype(np.int16)
    return np.clip(img, 0, 255).astype(np.uint8)


METRIC_KEYS = {"fine_lines", "laxity", "hyperpigmentation",
               "vascularity", "symmetry", "hairline"}


def _no_forbidden_words(label: str) -> None:
    low = label.lower()
    for w in FORBIDDEN_WORDS:
        assert w not in low, f"forbidden word {w!r} in label: {label!r}"


def test_run_all_metrics_returns_six(synth_image, synth_face) -> None:
    results = metrics.run_all_metrics(synth_image, synth_face, capture_quality_score=80)
    assert len(results) == 6
    assert {r.key for r in results} == METRIC_KEYS


def test_every_metric_has_required_fields(synth_image, synth_face) -> None:
    for r in metrics.run_all_metrics(synth_image, synth_face, capture_quality_score=80):
        d = r.to_dict()
        # Required fields
        assert d["key"] in METRIC_KEYS
        # vascularity is allowed to have score=None too (categorical), but the
        # current implementation always assigns one for trend continuity.
        assert "score" in d
        # percentile starts None — filled by callers via percentile.py
        assert "percentile" in d
        assert 0.0 <= d["confidence"] <= 1.0
        assert isinstance(d["label"], str) and d["label"]
        _no_forbidden_words(d["label"])


def test_vascularity_is_categorical(synth_image, synth_face) -> None:
    results = {r.key: r for r in metrics.run_all_metrics(
        synth_image, synth_face, capture_quality_score=80)}
    v = results["vascularity"]
    assert v.category in {"not_prominent", "mild", "prominent"}


def test_hairline_is_experimental(synth_image, synth_face) -> None:
    results = {r.key: r for r in metrics.run_all_metrics(
        synth_image, synth_face, capture_quality_score=80)}
    assert results["hairline"].detail.get("experimental") is True


def test_low_capture_quality_reduces_confidence(synth_image, synth_face) -> None:
    high = metrics.run_all_metrics(synth_image, synth_face, capture_quality_score=95)
    low  = metrics.run_all_metrics(synth_image, synth_face, capture_quality_score=30)
    for hr, lr in zip(high, low):
        assert lr.confidence < hr.confidence + 1e-6


def test_no_forbidden_words_in_any_metric_label(synth_image, synth_face) -> None:
    for r in metrics.run_all_metrics(synth_image, synth_face, capture_quality_score=80):
        _no_forbidden_words(r.label)


def test_percentile_lookup_against_reference_population() -> None:
    from pathlib import Path
    from app.percentile import percentile_for

    db = Path(__file__).resolve().parents[2] / "data" / "yuun.db"
    p = percentile_for(db, "fine_lines", score=80, fitz="III", age_band="36-45")
    assert p is not None and 0.0 <= p <= 100.0

    # Reference-pop scores exist for vascularity too (it's reported as a
    # category in the UI but stored as a numeric score for trend continuity),
    # so the percentile lookup returns a number.
    assert percentile_for(db, "vascularity", 80, "III", "36-45") is not None
