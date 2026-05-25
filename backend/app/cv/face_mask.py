"""Build a binary face-skin mask from FaceMesh landmarks.

Excludes eyes, brows, and mouth so per-pixel skin statistics (colour,
texture, vesselness) don't pick up non-skin features.
"""

from __future__ import annotations

import cv2
import numpy as np

from .face_mesh import FaceMeshResult

# Outer face oval (FaceMesh canonical face oval ring).
FACE_OVAL = [
    10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361,
    288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149,
    150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103,
    67, 109,
]

# Left/right eye regions (canonical FaceMesh eye contours).
LEFT_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
RIGHT_EYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]

# Left/right brows.
LEFT_BROW = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
RIGHT_BROW = [336, 296, 334, 293, 300, 285, 295, 282, 283, 276]

# Mouth (outer lip ring).
MOUTH = [
    61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291,
    409, 270, 269, 267, 0, 37, 39, 40, 185,
]


def _polygon(mask: np.ndarray, pts: np.ndarray, idxs: list[int], value: int) -> None:
    poly = pts[idxs].astype(np.int32)
    cv2.fillConvexPoly(mask, poly, value)


def build_skin_mask(face: FaceMeshResult) -> np.ndarray:
    """Return a uint8 mask of shape (H, W) — 255 inside face-skin, 0 outside.

    Cuts out eyes, brows, and mouth.
    """
    h, w = face.image_shape
    pts = face.landmarks_px
    mask = np.zeros((h, w), dtype=np.uint8)
    # Fill face oval with 255.
    cv2.fillPoly(mask, [pts[FACE_OVAL].astype(np.int32)], 255)
    # Subtract eyes, brows, mouth.
    for idxs in (LEFT_EYE, RIGHT_EYE, LEFT_BROW, RIGHT_BROW, MOUTH):
        _polygon(mask, pts, idxs, 0)
    return mask
