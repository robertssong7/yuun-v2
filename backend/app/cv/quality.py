"""Capture-quality gate (Section 6 of the build manifest).

Scores a captured frame on five sub-axes:

  1. brightness / exposure adequacy
  2. lighting evenness across the face (low shadow variance)
  3. face detected and roughly frontal
  4. sharpness (variance of Laplacian → low blur)
  5. adequate resolution

Combines into a single 0–100 `capture_quality_score` and returns the
per-axis numbers plus human-readable rejection reasons.

NO METRIC SCORING HAPPENS HERE.  A frame that fails the gate is rejected
without computing any of the six metrics; the user is told what was wrong
and asked to retake.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, field
from typing import Optional

import cv2
import numpy as np

from .face_mesh import (
    detect_face_mesh,
    FaceMeshResult,
    LM_LEFT_EYE_OUTER,
    LM_RIGHT_EYE_OUTER,
    LM_NOSE_TIP,
    LM_CHIN,
)

# Tunables — picked for an uncontrolled home camera under typical capture
# conditions, with the screen white-flash on.
MIN_RESOLUTION_PIXELS = 480 * 360       # below this we can't reliably score
TARGET_RESOLUTION_PIXELS = 1280 * 720   # at or above, full credit
MIN_FACE_FRACTION = 0.06                 # face bbox area / image area
SHARPNESS_BLUR_THRESHOLD = 50.0         # variance of Laplacian < 50 → blurry
SHARPNESS_TARGET = 250.0                # at or above → full credit
BRIGHTNESS_LOW = 60.0                    # mean luma below this → too dark
BRIGHTNESS_HIGH = 220.0                  # above this → over-exposed
SHADOW_EVENNESS_TARGET = 0.18           # coeff-of-variation across face quadrants
FRONTALITY_TOLERANCE_PX_RATIO = 0.10    # nose offset from inter-pupillary midpoint

OVERALL_PASS_SCORE = 60                  # gate floor


@dataclass
class QualityResult:
    score: int                     # 0–100
    brightness: float              # 0–1
    evenness: float                # 0–1
    sharpness: float               # 0–1
    face_detected: bool
    face_frontality: float         # 0–1, 1 = perfectly frontal
    resolution_pixels: int
    rejected: bool
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _resolution_subscore(h: int, w: int) -> float:
    pix = h * w
    if pix < MIN_RESOLUTION_PIXELS:
        return 0.0
    return float(min(1.0, pix / TARGET_RESOLUTION_PIXELS))


def _sharpness_subscore(gray: np.ndarray) -> tuple[float, float]:
    # Variance of Laplacian — classic blur metric.
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    sub = max(0.0, min(1.0, (lap_var - SHARPNESS_BLUR_THRESHOLD) /
                              (SHARPNESS_TARGET - SHARPNESS_BLUR_THRESHOLD)))
    return sub, lap_var


def _brightness_subscore(face_gray: np.ndarray) -> tuple[float, float]:
    mean = float(face_gray.mean())
    if mean < BRIGHTNESS_LOW:
        sub = max(0.0, mean / BRIGHTNESS_LOW)
    elif mean > BRIGHTNESS_HIGH:
        sub = max(0.0, (255.0 - mean) / (255.0 - BRIGHTNESS_HIGH))
    else:
        sub = 1.0
    return sub, mean


def _evenness_subscore(face_gray: np.ndarray) -> float:
    """Lighting evenness via coefficient of variation across face quadrants.

    A perfectly evenly lit face has equal mean luma in all four quadrants
    and therefore a tiny CoV; heavy side-lighting produces a large CoV.
    """
    h, w = face_gray.shape
    if h < 4 or w < 4:
        return 0.0
    half_h, half_w = h // 2, w // 2
    quadrants = [
        face_gray[:half_h, :half_w], face_gray[:half_h, half_w:],
        face_gray[half_h:, :half_w], face_gray[half_h:, half_w:],
    ]
    means = np.array([q.mean() for q in quadrants])
    cov = float(means.std() / max(1.0, means.mean()))
    sub = max(0.0, 1.0 - cov / SHADOW_EVENNESS_TARGET)
    return min(1.0, sub)


def _frontality_subscore(face: FaceMeshResult) -> float:
    """Frontality = how close the nose tip sits to the eye-midpoint x.

    Normalised by the inter-pupillary distance.  Perfect frontal gives 1.0;
    a strong head turn yaws the nose off-midpoint and the score drops.
    """
    lm = face.landmarks_px
    left_eye = lm[LM_LEFT_EYE_OUTER]
    right_eye = lm[LM_RIGHT_EYE_OUTER]
    nose = lm[LM_NOSE_TIP]
    chin = lm[LM_CHIN]
    eye_mid_x = (left_eye[0] + right_eye[0]) / 2.0
    ipd = float(np.linalg.norm(right_eye - left_eye)) or 1.0
    yaw_off = abs(nose[0] - eye_mid_x) / ipd
    # Pitch — nose-to-chin vertical relative to eye-mid-to-chin.
    eye_mid_y = (left_eye[1] + right_eye[1]) / 2.0
    vert = chin[1] - eye_mid_y
    nose_to_chin = chin[1] - nose[1]
    pitch_off = 0.0 if vert <= 0 else abs(0.55 - (nose_to_chin / vert))
    off = max(yaw_off, pitch_off)
    return max(0.0, min(1.0, 1.0 - off / FRONTALITY_TOLERANCE_PX_RATIO))


def evaluate(image_bgr: np.ndarray) -> QualityResult:
    """Run the gate.  Always returns a QualityResult — never raises."""
    h, w = image_bgr.shape[:2]
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)

    reasons: list[str] = []

    # Resolution
    res_sub = _resolution_subscore(h, w)
    if res_sub == 0.0:
        reasons.append("Resolution too low — please use a higher-res camera.")

    # Sharpness
    sharp_sub, lap_var = _sharpness_subscore(gray)
    if lap_var < SHARPNESS_BLUR_THRESHOLD:
        reasons.append("Image is blurry — hold still and tap to focus.")

    # Face
    face = detect_face_mesh(image_bgr)
    if face is None:
        reasons.append("No face detected — please centre your face in the viewfinder.")
        return QualityResult(
            score=0, brightness=0.0, evenness=0.0, sharpness=sharp_sub,
            face_detected=False, face_frontality=0.0,
            resolution_pixels=h * w, rejected=True, reasons=reasons,
        )

    fbb = face.bbox
    face_area = (fbb[2] - fbb[0]) * (fbb[3] - fbb[1])
    if face_area / (h * w) < MIN_FACE_FRACTION:
        reasons.append("Face too small — move closer to the camera.")

    face_gray = gray[fbb[1]:fbb[3], fbb[0]:fbb[2]]
    if face_gray.size == 0:
        reasons.append("Face region empty — please re-frame and retake.")
        return QualityResult(
            score=0, brightness=0.0, evenness=0.0, sharpness=sharp_sub,
            face_detected=True, face_frontality=0.0,
            resolution_pixels=h * w, rejected=True, reasons=reasons,
        )

    bright_sub, mean_luma = _brightness_subscore(face_gray)
    if mean_luma < BRIGHTNESS_LOW:
        reasons.append("Too dark — face a window or turn on a light.")
    elif mean_luma > BRIGHTNESS_HIGH:
        reasons.append("Over-exposed — move away from direct light.")

    even_sub = _evenness_subscore(face_gray)
    if even_sub < 0.5:
        reasons.append("Uneven lighting — shadow on one side of the face.")

    front_sub = _frontality_subscore(face)
    if front_sub < 0.5:
        reasons.append("Face not frontal — look straight at the camera.")

    # Weighted combine.  Brightness, evenness, sharpness, frontality each
    # weight 20%; resolution 20%.  All on the same 0–1 scale.
    score_01 = (
        0.20 * bright_sub +
        0.20 * even_sub +
        0.20 * sharp_sub +
        0.20 * front_sub +
        0.20 * res_sub
    )
    score = int(round(score_01 * 100))
    rejected = score < OVERALL_PASS_SCORE or bool(reasons)

    return QualityResult(
        score=score,
        brightness=round(bright_sub, 3),
        evenness=round(even_sub, 3),
        sharpness=round(sharp_sub, 3),
        face_detected=True,
        face_frontality=round(front_sub, 3),
        resolution_pixels=h * w,
        rejected=rejected,
        reasons=reasons,
    )
