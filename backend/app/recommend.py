"""Wellness-recommendation endpoint (Section 7 → CP7).

Calls TokenRouter (OpenAI-compatible) with the system prompt from posture.py.
Post-call validator rejects any forbidden vocabulary; on rejection we retry
once with an even stricter prompt, then fall back to a safe canned message
so the pilot never hands the user disallowed copy.
"""

from __future__ import annotations

from typing import Iterable

from openai import OpenAI

from .config import SETTINGS
from .posture import SYSTEM_PROMPT, find_forbidden, assert_clean


FALLBACK_TEXT = (
    "Here are a few gentle notes from today's scan. The tracked features moved "
    "in expected ranges — nothing that calls for any change in your routine. "
    "For the most consistent readings over weeks, keep capturing at roughly the "
    "same time of day, with a window or screen-light on your face and a neutral "
    "expression. Sleep, water, and a light daily SPF are the highest-leverage "
    "habits for the slow-moving features Yuun tracks.\n\n"
    "Next-time tip: face a window or your bright laptop screen, hold the camera "
    "at eye level, and stay still for the three-second countdown."
)


def _format_metric_summary(metrics: Iterable[dict]) -> str:
    lines: list[str] = []
    for m in metrics:
        bits = [f"- {m['key']}: score={m.get('score')}"]
        if m.get("category"):
            bits.append(f"category={m['category']}")
        if m.get("percentile") is not None:
            bits.append(f"percentile={m['percentile']}")
        bits.append(f"confidence={m['confidence']:.2f}")
        bits.append(f"label='{m['label']}'")
        lines.append(", ".join(bits))
    return "\n".join(lines)


def _build_user_prompt(metrics: list[dict], capture_quality: int) -> str:
    return (
        f"Today's capture-quality score was {capture_quality}/100.\n\n"
        f"Per-metric readings:\n{_format_metric_summary(metrics)}\n\n"
        "Write the user's note now."
    )


def generate_recommendation(metrics: list[dict], capture_quality: int) -> dict:
    """Returns {'text': str, 'model': str, 'fallback': bool}.

    Never returns text containing forbidden vocabulary.
    """
    if not SETTINGS.llm_enabled:
        return {"text": FALLBACK_TEXT, "model": "fallback", "fallback": True}

    client = OpenAI(
        api_key=SETTINGS.tokenrouter_api_key,
        base_url=SETTINGS.tokenrouter_base_url,
    )
    user_prompt = _build_user_prompt(metrics, capture_quality)

    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=SETTINGS.tokenrouter_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=600,
                temperature=0.4,
            )
            text = (response.choices[0].message.content or "").strip()
        except Exception:
            return {"text": FALLBACK_TEXT, "model": "fallback", "fallback": True}

        hits = find_forbidden(text)
        if not hits:
            return {"text": text, "model": SETTINGS.tokenrouter_model, "fallback": False}
        # Add a stricter reminder and try one more time.
        user_prompt += (
            f"\n\nIMPORTANT: your last draft used disallowed words: {hits}. "
            "Rewrite the note without ever using those words or the words "
            "diagnose, clinical, medical, proven, treat, or detect disease. "
            "Stay strictly within wellness self-care framing."
        )

    return {"text": FALLBACK_TEXT, "model": "fallback", "fallback": True}


# Convenience: the validator the audit script also uses.
__all__ = ["generate_recommendation", "FALLBACK_TEXT", "assert_clean"]
