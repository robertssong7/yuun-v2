"""MediaPipe Face Landmarker wrapper.

Uses the MediaPipe Tasks vision API (mp 0.10+).  Loads the bundled model file
`face_landmarker.task` from `app/cv/models/` once and reuses the landmarker
for the life of the process.

Returns the 478-point face landmarks (image-space pixel coords, drops the
iris refinement points so callers can index against the canonical 468
FaceMesh scheme) plus the face bounding box.  All downstream CV (capture-
quality gate + the six metrics) talks to this module rather than touching
MediaPipe directly.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Optional

import numpy as np

MODEL_PATH = Path(__file__).resolve().parent / "models" / "face_landmarker.task"

_landmarker = None
_lock = Lock()


def _get_landmarker():
    """Load the FaceLandmarker once; reuse across calls (thread-safe init)."""
    global _landmarker
    if _landmarker is None:
        with _lock:
            if _landmarker is None:
                import mediapipe as mp
                from mediapipe.tasks import python as mp_python
                from mediapipe.tasks.python import vision as mp_vision

                base_options = mp_python.BaseOptions(model_asset_path=str(MODEL_PATH))
                options = mp_vision.FaceLandmarkerOptions(
                    base_options=base_options,
                    running_mode=mp_vision.RunningMode.IMAGE,
                    num_faces=1,
                    min_face_detection_confidence=0.5,
                    min_face_presence_confidence=0.5,
                    min_tracking_confidence=0.5,
                    output_face_blendshapes=False,
                    output_facial_transformation_matrixes=False,
                )
                _landmarker = mp_vision.FaceLandmarker.create_from_options(options)
    return _landmarker


@dataclass(frozen=True)
class FaceMeshResult:
    landmarks_px: np.ndarray   # shape (468, 2) — (x, y) pixel coords
    bbox: tuple[int, int, int, int]  # (x0, y0, x1, y1)
    image_shape: tuple[int, int]     # (h, w)

    @property
    def width(self) -> int:
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> int:
        return self.bbox[3] - self.bbox[1]


def detect_face_mesh(image_bgr: np.ndarray) -> Optional[FaceMeshResult]:
    """Return mesh landmarks for the largest face in `image_bgr`, or None."""
    import mediapipe as mp

    h, w = image_bgr.shape[:2]
    image_rgb = np.ascontiguousarray(image_bgr[:, :, ::-1])
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image_rgb)

    landmarker = _get_landmarker()
    with _lock:
        result = landmarker.detect(mp_image)

    if not result.face_landmarks:
        return None

    lm = result.face_landmarks[0]
    # Canonical FaceMesh scheme is 468 points; the modern landmarker emits
    # 478 (including 10 iris points 468–477).  Keep the first 468 so existing
    # index constants below remain valid.
    pts = np.array([[p.x * w, p.y * h] for p in lm[:468]], dtype=np.float32)
    x0 = int(max(0, pts[:, 0].min()))
    y0 = int(max(0, pts[:, 1].min()))
    x1 = int(min(w, pts[:, 0].max()))
    y1 = int(min(h, pts[:, 1].max()))
    return FaceMeshResult(landmarks_px=pts, bbox=(x0, y0, x1, y1), image_shape=(h, w))


# Useful landmark index groups (Face Mesh 468-landmark scheme).
LM_LEFT_EYE_OUTER = 33
LM_RIGHT_EYE_OUTER = 263
LM_NOSE_TIP = 1
LM_CHIN = 152
LM_LEFT_CHEEK = 234
LM_RIGHT_CHEEK = 454
LM_FOREHEAD_LEFT = 21
LM_FOREHEAD_MID = 10
LM_FOREHEAD_RIGHT = 251
LM_MOUTH_LEFT = 61
LM_MOUTH_RIGHT = 291

# Symmetric landmark pairs used by Section 4 metric #5.
SYMMETRIC_PAIRS: list[tuple[int, int]] = [
    (33, 263), (133, 362), (159, 386), (145, 374),
    (61, 291), (78, 308), (172, 397),
    (234, 454), (132, 361), (58, 288),
    (70, 300), (107, 336),
]

# Jawline (left → right) for laxity (metric #2).
JAWLINE_INDICES = [
    234, 93, 132, 58, 172, 136, 150, 149, 176, 148,
    152, 377, 400, 378, 379, 365, 397, 288, 361, 323, 454,
]

# ROIs for fine-lines metric #1.
PERIORBITAL_LEFT = [33, 130, 247, 30, 29, 27, 28, 56, 25]
PERIORBITAL_RIGHT = [263, 359, 467, 260, 259, 257, 258, 286, 255]
FOREHEAD = [10, 338, 297, 332, 284, 251, 21, 54, 103, 67, 109]
NASOLABIAL_LEFT = [203, 206, 216, 212, 202, 169, 170, 140]
NASOLABIAL_RIGHT = [423, 426, 436, 432, 422, 394, 395, 369]
