"""Recommendation endpoint tests.

We do NOT make a real LLM call in this test (network-flaky); instead we
exercise the posture validator and the fallback path.  An optional
integration test below makes a real TokenRouter call when
RUN_LIVE_LLM=1 is set in the environment.
"""

from __future__ import annotations

import os

import pytest

from app import recommend
from app.posture import find_forbidden, assert_clean, FORBIDDEN_PATTERNS


METRIC_PAYLOAD = [
    {"key": "fine_lines", "score": 82, "category": None, "percentile": 70.5,
     "confidence": 0.88, "label": "minimal visible lines in tracked regions",
     "detail": {}},
    {"key": "laxity", "score": 78, "category": None, "percentile": 62.0,
     "confidence": 0.42, "label": "baseline still being established — early reading",
     "detail": {}},
    {"key": "hyperpigmentation", "score": 70, "category": None, "percentile": 55.0,
     "confidence": 0.84, "label": "a few discrete darker spots visible",
     "detail": {}},
    {"key": "vascularity", "score": 90, "category": "not_prominent",
     "percentile": 78.0, "confidence": 0.72,
     "label": "no prominent vessels visible in tracked regions", "detail": {}},
    {"key": "symmetry", "score": 86, "category": None, "percentile": 80.0,
     "confidence": 0.85,
     "label": "tracked landmarks read close to mirror-symmetric", "detail": {}},
    {"key": "hairline", "score": 75, "category": None, "percentile": 60.0,
     "confidence": 0.50,
     "label": "hairline reads dense and consistent in tracked band", "detail": {}},
]


def test_posture_finds_forbidden_words() -> None:
    cases = [
        "This will diagnose your condition.",
        "Clinical advice from your AI doctor.",
        "Medical-grade analysis follows.",
        "Scientifically proven results.",
        "Use this product to treat acne.",
        "Designed to detect disease early.",
    ]
    for s in cases:
        assert find_forbidden(s), f"should have flagged: {s!r}"


def test_posture_passes_clean_text() -> None:
    s = (
        "Today's note: your fine-lines and symmetry readings look steady. "
        "Hydration and a daily SPF are great wellness habits. Hold still for "
        "the countdown next time."
    )
    assert find_forbidden(s) == []
    assert_clean(s)


def test_fallback_text_is_clean() -> None:
    assert_clean(recommend.FALLBACK_TEXT)


def test_recommend_returns_text_and_no_forbidden() -> None:
    """Force the fallback path (no LLM available) and validate the result."""
    # Temporarily disable the LLM regardless of env.
    from app import config
    saved = config.SETTINGS
    object.__setattr__(saved, "tokenrouter_api_key", "")  # force llm_enabled=False
    try:
        out = recommend.generate_recommendation(METRIC_PAYLOAD, capture_quality=82)
    finally:
        object.__setattr__(saved, "tokenrouter_api_key", os.environ.get("TOKENROUTER_API_KEY", ""))
    assert isinstance(out["text"], str) and out["text"].strip()
    assert out["model"] in {"fallback", "anthropic/claude-sonnet-4.6"}
    assert find_forbidden(out["text"]) == []


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_LLM") != "1",
    reason="set RUN_LIVE_LLM=1 to hit TokenRouter for real",
)
def test_recommend_real_llm_call_returns_clean_text() -> None:
    out = recommend.generate_recommendation(METRIC_PAYLOAD, capture_quality=82)
    assert isinstance(out["text"], str) and out["text"].strip()
    assert find_forbidden(out["text"]) == []
