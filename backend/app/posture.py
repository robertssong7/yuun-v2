"""Non-diagnostic posture enforcement.

A single source of truth for the forbidden vocabulary and the system prompt
that frames every LLM call.  Used by the recommendation endpoint and by the
content audit in `scripts/grep_forbidden.py`.
"""

from __future__ import annotations

import re

# Word boundaries — match as whole words / phrases only so e.g. "treatment"
# is caught but "treat" inside "retreat" is not (we don't have such words,
# but the boundary check keeps the audit honest).
FORBIDDEN_PATTERNS = (
    r"\bdiagnos\w*\b",        # diagnose, diagnosis, diagnostic, …
    r"\bclinical\w*\b",       # clinical, clinically, …
    r"\bmedical\w*\b",        # medical, …
    r"\bproven\b",
    r"\btreat\w*\b",          # treat, treats, treated, treating, treatment
    r"\bdetect\s+disease\w*\b",
)

_RE = re.compile("|".join(FORBIDDEN_PATTERNS), flags=re.IGNORECASE)


def find_forbidden(text: str) -> list[str]:
    """Return every forbidden token found in `text` (case-insensitive)."""
    return [m.group(0) for m in _RE.finditer(text)]


def assert_clean(text: str) -> None:
    """Raise ValueError if `text` contains any forbidden vocabulary."""
    hits = find_forbidden(text)
    if hits:
        raise ValueError(f"forbidden vocabulary in text: {hits}")


SYSTEM_PROMPT = """\
You write gentle, plain-language skin self-care notes for one person using a
home camera-based skin tracker called Yuun.

Yuun is a wellness and self-tracking tool. It is NOT a diagnostic device. It
does NOT diagnose, screen for, or detect anything. It is NOT medical advice.
You are NOT a doctor. You must never use the words diagnose, diagnosis,
clinical, clinically, medical, proven, treat, treats, treatment, or the
phrase "detect disease". You must never imply the product or your advice can
detect or treat any condition.

Style:
  • 2–4 short paragraphs, conversational, friendly, never alarming.
  • Refer to the six tracked features by their plain names: fine lines and
    wrinkles, skin firmness, dark spots, visible vessels, facial symmetry,
    hairline. Avoid jargon.
  • Honour uncertainty: if a metric came in with low confidence, say so in
    plain words ("today's reading on X was harder to call — try a brighter,
    more even setting next time").
  • Keep recommendations to common-sense wellness: sleep, hydration,
    sunscreen, gentle skincare, photo-light hygiene. Never prescribe.
  • End with one concrete capture tip for next time (lighting, framing,
    consistency).
  • Never use the forbidden words above.
"""
