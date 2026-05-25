"""The six v2 metrics (Section 4 of the build manifest).

Each metric function takes the captured frame, the FaceMesh result, and the
overall capture-quality score, and returns a `MetricResult` with:

  - key (one of the six metric keys)
  - score (0–100, or None for categorical metrics)
  - category (vascularity only; None elsewhere)
  - percentile (filled by callers via percentile.py)
  - confidence (0–1; = capture_quality/100 × region_quality)
  - label (plain-language, non-diagnostic short string)
  - detail (per-metric extras for the UI)

Higher score = less of the tracked feature (so "100" = "minimal visible fine
lines" not "lots of visible fine lines").  Confidence is gated by both the
overall capture quality and how well the metric's ROI was resolved.

Non-diagnostic posture: no metric uses the words diagnose / clinical /
medical / treat / proven / detect disease.  A grep audit runs in CP7.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np
from skimage.color import rgb2lab
from skimage.filters import frangi, gabor

from .face_mesh import (
    FaceMeshResult,
    LM_LEFT_EYE_OUTER,
    LM_RIGHT_EYE_OUTER,
    LM_NOSE_TIP,
    LM_CHIN,
    SYMMETRIC_PAIRS,
    JAWLINE_INDICES,
    PERIORBITAL_LEFT,
    PERIORBITAL_RIGHT,
    FOREHEAD,
    NASOLABIAL_LEFT,
    NASOLABIAL_RIGHT,
)
from .face_mask import build_skin_mask


@dataclass
class MetricResult:
    key: str
    score: Optional[int]
    category: Optional[str]
    confidence: float
    label: str
    detail: dict = field(default_factory=dict)
    percentile: Optional[float] = None

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "score": self.score,
            "category": self.category,
            "percentile": self.percentile,
            "confidence": round(self.confidence, 3),
            "label": self.label,
            "detail": self.detail,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _roi_from_indices(face: FaceMeshResult, indices: list[int],
                      padding: int = 6) -> Optional[tuple[int, int, int, int]]:
    """Return a tight bbox (x0,y0,x1,y1) clipped to the image."""
    pts = face.landmarks_px[indices]
    h, w = face.image_shape
    x0 = int(max(0, pts[:, 0].min() - padding))
    y0 = int(max(0, pts[:, 1].min() - padding))
    x1 = int(min(w, pts[:, 0].max() + padding))
    y1 = int(min(h, pts[:, 1].max() + padding))
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    return x0, y0, x1, y1


def _region_quality(face: FaceMeshResult, capture_quality_01: float,
                    bbox: Optional[tuple[int, int, int, int]]) -> float:
    """How well-resolved is this metric's ROI.  0–1."""
    if bbox is None:
        return 0.0
    h, w = face.image_shape
    x0, y0, x1, y1 = bbox
    area = (x1 - x0) * (y1 - y0)
    rel = area / max(1, h * w)
    # Larger relative ROI → higher region quality, plateauing at 5% of image.
    region = min(1.0, rel / 0.05)
    return float(capture_quality_01 * region)


def _bucket_label(score: int, low: str, mid: str, high: str) -> str:
    if score >= 75:
        return high
    if score >= 50:
        return mid
    return low


# ---------------------------------------------------------------------------
# 1. Fine lines & wrinkles
# Method: Gabor filter bank (multi-orientation) + Frangi ridge filter on
# periorbital, forehead, nasolabial ROIs.  Aggregate normalised ridge density.
# ---------------------------------------------------------------------------

def _ridge_density(gray_roi: np.ndarray) -> float:
    """Aggregate ridge/line energy in a small ROI.  Returns 0–1."""
    if gray_roi.size == 0:
        return 0.0
    g = gray_roi.astype(np.float32) / 255.0
    # Gabor bank — 4 orientations, 1 frequency.  We take the max magnitude.
    responses = []
    for theta in (0.0, np.pi / 4, np.pi / 2, 3 * np.pi / 4):
        real, _imag = gabor(g, frequency=0.25, theta=theta)
        responses.append(np.abs(real))
    gab = np.maximum.reduce(responses)
    # Frangi vesselness — sensitive to thin tubular structures (wrinkles).
    fr = frangi(g, sigmas=(1.0, 1.5, 2.0), black_ridges=True)
    combined = 0.55 * (gab / max(1e-6, gab.max())) + 0.45 * (fr / max(1e-6, fr.max()))
    # Energy = fraction of pixels above 0.5 of the local max.
    density = float((combined > 0.5).mean())
    return min(1.0, density * 3.0)  # rescale — densities are typically small


def fine_lines(image_bgr: np.ndarray, face: FaceMeshResult,
               capture_quality_01: float) -> MetricResult:
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    rois: list[tuple[str, Optional[tuple[int, int, int, int]]]] = [
        ("periorbital_left", _roi_from_indices(face, PERIORBITAL_LEFT)),
        ("periorbital_right", _roi_from_indices(face, PERIORBITAL_RIGHT)),
        ("forehead", _roi_from_indices(face, FOREHEAD)),
        ("nasolabial_left", _roi_from_indices(face, NASOLABIAL_LEFT)),
        ("nasolabial_right", _roi_from_indices(face, NASOLABIAL_RIGHT)),
    ]
    densities = {}
    valid_bbox = None
    for name, bbox in rois:
        if bbox is None:
            densities[name] = None
            continue
        valid_bbox = bbox
        x0, y0, x1, y1 = bbox
        densities[name] = round(_ridge_density(gray[y0:y1, x0:x1]), 4)

    valid = [v for v in densities.values() if v is not None]
    if not valid:
        return MetricResult(
            key="fine_lines", score=None, category=None,
            confidence=0.0,
            label="couldn't resolve forehead and eye regions clearly",
            detail={"regions": densities},
        )
    mean_density = float(np.mean(valid))
    # Lower density → higher score (fewer lines).
    score = int(round(max(0.0, min(1.0, 1.0 - mean_density)) * 100))
    label = _bucket_label(
        score,
        low="lines visible across forehead and around eyes",
        mid="some visible periorbital and forehead lines",
        high="minimal visible lines in tracked regions",
    )
    confidence = _region_quality(face, capture_quality_01, valid_bbox)
    return MetricResult(
        key="fine_lines", score=score, category=None,
        confidence=confidence, label=label,
        detail={"region_density": densities, "mean_density": round(mean_density, 4)},
    )


# ---------------------------------------------------------------------------
# 2. Skin laxity / sagging
# Method: geometric analysis of jawline + mid-face landmarks vs the user's
# own baseline.  Without a baseline (first sessions), we report a relative
# jawline-curvature score and flag low confidence.
# ---------------------------------------------------------------------------

def _jawline_curvature(face: FaceMeshResult) -> float:
    pts = face.landmarks_px[JAWLINE_INDICES]
    # Chord length vs polyline length — straighter jaw → ratio closer to 1.
    chord = float(np.linalg.norm(pts[-1] - pts[0]))
    poly = float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1)))
    if poly == 0:
        return 0.0
    return chord / poly  # 0..1


def laxity(image_bgr: np.ndarray, face: FaceMeshResult,
           capture_quality_01: float,
           user_baseline: Optional[dict] = None) -> MetricResult:
    curvature = _jawline_curvature(face)
    detail = {"jawline_chord_over_polyline": round(curvature, 4)}
    if user_baseline and "jawline_chord_over_polyline" in user_baseline:
        baseline = user_baseline["jawline_chord_over_polyline"]
        delta = curvature - baseline
        # Negative delta (more curved than baseline) → lower score.
        score = int(round(max(0, min(100, 70 - delta * 400))))
        confidence = capture_quality_01 * 0.9
        label = _bucket_label(
            score,
            low="jawline contour notably softer than your baseline",
            mid="jawline contour slightly softer than your baseline",
            high="jawline contour holding close to your baseline",
        )
        detail["baseline"] = baseline
        detail["delta_vs_baseline"] = round(delta, 4)
    else:
        # No baseline yet — use the curvature itself as a rough score and
        # mark confidence low.
        score = int(round(max(0, min(100, curvature * 110))))
        confidence = capture_quality_01 * 0.4  # forced-low pre-baseline
        label = "baseline still being established — early reading"
        detail["baseline"] = None
    return MetricResult(
        key="laxity", score=score, category=None,
        confidence=confidence, label=label, detail=detail,
    )


# ---------------------------------------------------------------------------
# 3. Hyperpigmentation / dark spots
# Method: CIELAB.  Build local skin model from median L*, b*; find discrete
# regions with notable L* deficit and/or b* surplus.  Tonal only — no a* /
# redness consideration.
# ---------------------------------------------------------------------------

def hyperpigmentation(image_bgr: np.ndarray, face: FaceMeshResult,
                      capture_quality_01: float) -> MetricResult:
    skin_mask = build_skin_mask(face)
    rgb = image_bgr[:, :, ::-1].astype(np.float32) / 255.0
    lab = rgb2lab(rgb)
    L = lab[:, :, 0]
    b = lab[:, :, 2]

    skin = skin_mask > 0
    if skin.sum() < 500:
        return MetricResult(
            key="hyperpigmentation", score=None, category=None,
            confidence=0.0,
            label="couldn't resolve a clean skin region",
        )
    L_med = float(np.median(L[skin]))
    L_mad = float(np.median(np.abs(L[skin] - L_med)) + 1e-6)
    b_med = float(np.median(b[skin]))
    b_mad = float(np.median(np.abs(b[skin] - b_med)) + 1e-6)

    # A pixel is "darker than typical" if L is meaningfully below the median
    # AND b is at or above the median (yellow-ward = pigment, not shadow).
    spot_mask = (L < L_med - 1.5 * L_mad) & (b > b_med - 0.5 * b_mad)
    spot_mask = spot_mask & skin
    spot_pixels = int(spot_mask.sum())

    # Connected-component count of spots ≥ 8 px.
    spot_u8 = spot_mask.astype(np.uint8) * 255
    num_labels, _labels, stats, _ = cv2.connectedComponentsWithStats(spot_u8, connectivity=8)
    spot_count = int(sum(1 for i in range(1, num_labels) if stats[i, cv2.CC_STAT_AREA] >= 8))

    skin_area = int(skin.sum())
    spot_fraction = spot_pixels / max(1, skin_area)
    # Score: lower spot fraction and lower count → higher score.
    score_from_area = max(0.0, 1.0 - spot_fraction * 30.0)
    score_from_count = max(0.0, 1.0 - spot_count / 25.0)
    score = int(round(min(score_from_area, score_from_count) * 100))
    label = _bucket_label(
        score,
        low="multiple discrete darker spots visible",
        mid="a few discrete darker spots visible",
        high="very few discrete darker spots in the tracked area",
    )
    return MetricResult(
        key="hyperpigmentation", score=score, category=None,
        confidence=capture_quality_01,
        label=label,
        detail={
            "spot_count": spot_count,
            "spot_pixel_fraction": round(spot_fraction, 5),
            "lab_median": {"L": round(L_med, 2), "b": round(b_med, 2)},
        },
    )


# ---------------------------------------------------------------------------
# 4. Facial vascularity
# Method: Frangi vesselness on the skin region, plus Hough line detection on
# the response.  Report as a graded category — leaning binary, not a number.
# ---------------------------------------------------------------------------

def vascularity(image_bgr: np.ndarray, face: FaceMeshResult,
                capture_quality_01: float) -> MetricResult:
    skin_mask = build_skin_mask(face)
    if skin_mask.sum() < 500:
        return MetricResult(
            key="vascularity", score=None, category="not_prominent",
            confidence=0.0,
            label="couldn't resolve a clean skin region",
        )
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    fr = frangi(gray, sigmas=(0.8, 1.2, 1.6), black_ridges=True)
    fr = fr / max(1e-6, fr.max())
    fr_masked = fr * (skin_mask > 0)

    # Threshold + Hough line detection.
    binary = (fr_masked > 0.35).astype(np.uint8) * 255
    lines = cv2.HoughLinesP(binary, 1, np.pi / 180, threshold=30,
                            minLineLength=15, maxLineGap=4)
    line_count = 0 if lines is None else int(len(lines))
    vessel_fraction = float((fr_masked > 0.35).mean())

    if line_count >= 8 or vessel_fraction > 0.012:
        category, label = "prominent", "visible thread-like vessels in tracked regions"
        score = 35
    elif line_count >= 3 or vessel_fraction > 0.005:
        category, label = "mild", "a few subtle vessel-like lines in tracked regions"
        score = 65
    else:
        category, label = "not_prominent", "no prominent vessels visible in tracked regions"
        score = 90
    return MetricResult(
        key="vascularity", score=score, category=category,
        confidence=capture_quality_01 * 0.8,  # vascularity is noisier — derate
        label=label,
        detail={"line_count": line_count, "vessel_fraction": round(vessel_fraction, 5)},
    )


# ---------------------------------------------------------------------------
# 5. Facial symmetry & proportion
# Method: midline reflection on FaceMesh landmark pairs + classical
# proportion ratios.
# ---------------------------------------------------------------------------

def symmetry(image_bgr: np.ndarray, face: FaceMeshResult,
             capture_quality_01: float) -> MetricResult:
    lm = face.landmarks_px
    nose = lm[LM_NOSE_TIP]
    midline_x = float(nose[0])
    eye_l = lm[LM_LEFT_EYE_OUTER]
    eye_r = lm[LM_RIGHT_EYE_OUTER]
    ipd = float(np.linalg.norm(eye_r - eye_l)) or 1.0
    chin = lm[LM_CHIN]

    # Pairwise deltas — reflect the left point across midline, compare to right.
    deltas = []
    for li, ri in SYMMETRIC_PAIRS:
        if li == ri:
            continue
        lp = lm[li]
        rp = lm[ri]
        reflected = np.array([2 * midline_x - lp[0], lp[1]], dtype=np.float32)
        d = float(np.linalg.norm(reflected - rp)) / ipd
        deltas.append(d)
    mean_delta = float(np.mean(deltas)) if deltas else 0.0

    # Classical proportion — eye-spacing-to-eye-width.  Typical ~1.0.
    eye_width_l = abs(lm[133, 0] - lm[33, 0])
    eye_width_r = abs(lm[263, 0] - lm[362, 0])
    eye_spacing = abs(lm[133, 0] - lm[362, 0])
    width_mean = (eye_width_l + eye_width_r) / 2.0 or 1.0
    spacing_ratio = float(eye_spacing / width_mean)
    spacing_dev = abs(spacing_ratio - 1.0)

    # Combine: lower delta and lower deviation → higher score.
    sym_01 = max(0.0, 1.0 - mean_delta * 8.0)
    prop_01 = max(0.0, 1.0 - spacing_dev * 1.5)
    score = int(round((0.7 * sym_01 + 0.3 * prop_01) * 100))
    label = _bucket_label(
        score,
        low="notable side-to-side differences in tracked landmarks",
        mid="subtle side-to-side differences in tracked landmarks",
        high="tracked landmarks read close to mirror-symmetric",
    )
    return MetricResult(
        key="symmetry", score=score, category=None,
        confidence=capture_quality_01,
        label=label,
        detail={
            "mean_landmark_delta_ipd": round(mean_delta, 4),
            "eye_spacing_to_width_ratio": round(spacing_ratio, 3),
        },
    )


# ---------------------------------------------------------------------------
# 6. Hairline / hair density — EXPERIMENTAL
# Method: boundary segmentation at the top of the face frame + texture-based
# density estimation.  Marked EXPERIMENTAL in the UI.
# ---------------------------------------------------------------------------

def hairline(image_bgr: np.ndarray, face: FaceMeshResult,
             capture_quality_01: float) -> MetricResult:
    h, w = face.image_shape
    fbb = face.bbox
    # Look at a band ABOVE the highest face landmark, up to the image top.
    top_y = fbb[1]
    band_top = max(0, top_y - int(0.35 * (fbb[3] - fbb[1])))
    band_bottom = top_y
    band_left = fbb[0]
    band_right = fbb[2]
    if band_bottom - band_top < 8 or band_right - band_left < 8:
        return MetricResult(
            key="hairline", score=None, category=None,
            confidence=0.0,
            label="hairline at top of frame — not enough room to read",
            detail={"experimental": True},
        )
    band = image_bgr[band_top:band_bottom, band_left:band_right]
    gray = cv2.cvtColor(band, cv2.COLOR_BGR2GRAY)
    # Hair vs skin: rough cluster by darkness — hair pixels tend to be much
    # darker than the upper-forehead skin (works for most hair colours; the
    # EXPERIMENTAL flag covers cases where it doesn't).
    skin_proxy = int(np.percentile(gray, 75))
    hair_pixels = (gray < skin_proxy - 30).astype(np.uint8)
    hair_fraction = float(hair_pixels.mean())
    # Texture density along the hairline boundary.
    edges = cv2.Canny(band, 40, 120)
    edge_density = float(edges.mean() / 255.0)
    score = int(round(max(0.0, min(1.0,
        0.6 * hair_fraction + 0.4 * (1.0 - edge_density))) * 100))
    label = _bucket_label(
        score,
        low="recession or thinning visible at hairline",
        mid="some recession or thinning visible at hairline",
        high="hairline reads dense and consistent in tracked band",
    )
    return MetricResult(
        key="hairline", score=score, category=None,
        confidence=capture_quality_01 * 0.6,  # experimental — derate
        label=label,
        detail={
            "experimental": True,
            "hair_pixel_fraction": round(hair_fraction, 3),
            "edge_density": round(edge_density, 4),
        },
    )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def run_all_metrics(image_bgr: np.ndarray, face: FaceMeshResult,
                    capture_quality_score: int,
                    user_baseline: Optional[dict] = None) -> list[MetricResult]:
    q01 = capture_quality_score / 100.0
    return [
        fine_lines(image_bgr, face, q01),
        laxity(image_bgr, face, q01, user_baseline),
        hyperpigmentation(image_bgr, face, q01),
        vascularity(image_bgr, face, q01),
        symmetry(image_bgr, face, q01),
        hairline(image_bgr, face, q01),
    ]
