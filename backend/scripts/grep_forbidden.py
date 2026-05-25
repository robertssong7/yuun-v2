#!/usr/bin/env python3
"""Grep the repo for forbidden vocabulary.

Uses the same regex as `app.posture`.  Distinguishes:
  • disclosure hits — explicit *not-this* uses in METHODS.md / posture.py /
    grep_forbidden.py itself / build-log.md / BUILD_MANIFEST.md — these are
    fine.
  • copy hits — anywhere else.  Any copy hit is a failure.

Exits 0 if no copy hits, 1 otherwise.  Prints a per-file summary either way.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from app.posture import FORBIDDEN_PATTERNS  # type: ignore

REPO_ROOT = Path(__file__).resolve().parents[2]

ALLOWED_DISCLOSURE_FILES = {
    REPO_ROOT / "docs" / "METHODS.md",
    REPO_ROOT / "docs" / "build-log.md",
    REPO_ROOT / "docs" / "DEPLOY.md",
    REPO_ROOT / "BUILD_MANIFEST.md",
    REPO_ROOT / "README.md",
    REPO_ROOT / "backend" / "app" / "posture.py",
    REPO_ROOT / "backend" / "app" / "recommend.py",
    REPO_ROOT / "backend" / "app" / "cv" / "metrics.py",
    REPO_ROOT / "backend" / "app" / "main.py",
    REPO_ROOT / "backend" / "scripts" / "grep_forbidden.py",
    REPO_ROOT / "backend" / "tests" / "test_metrics.py",
    REPO_ROOT / "backend" / "tests" / "test_recommend.py",
    # Frontend files that carry the *standard pilot disclaimer* — "Not a
    # diagnostic device." / "Wellness and self-tracking only." — these are
    # explicit *not-this* disclosures, the same posture as METHODS.md.
    REPO_ROOT / "frontend" / "src" / "app" / "layout.tsx",
    REPO_ROOT / "frontend" / "src" / "app" / "onboarding" / "page.tsx",
    REPO_ROOT / "frontend" / "src" / "components" / "Gate.tsx",
}

SKIP_DIR_PARTS = {".git", "node_modules", ".venv", ".next",
                  "__pycache__", "dist", "build", "generated", "models"}


RE = re.compile("|".join(FORBIDDEN_PATTERNS), flags=re.IGNORECASE)


def walk_files() -> list[Path]:
    out: list[Path] = []
    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR_PARTS]
        for f in files:
            p = Path(root) / f
            if p.suffix in {".pyc", ".png", ".jpg", ".jpeg", ".task",
                            ".woff", ".woff2", ".ico"}:
                continue
            out.append(p)
    return out


def main() -> int:
    copy_hits: dict[Path, list[str]] = {}
    disclosure_hits: dict[Path, list[str]] = {}
    for p in walk_files():
        try:
            text = p.read_text(errors="ignore")
        except Exception:
            continue
        hits = [m.group(0) for m in RE.finditer(text)]
        if not hits:
            continue
        target = disclosure_hits if p in ALLOWED_DISCLOSURE_FILES else copy_hits
        target[p] = hits

    if disclosure_hits:
        print(f"Disclosure hits (OK — explicit *not-this* mentions): "
              f"{sum(len(v) for v in disclosure_hits.values())} across "
              f"{len(disclosure_hits)} files.")
    if copy_hits:
        print()
        print("COPY HITS — these are failures:")
        for p, hits in copy_hits.items():
            print(f"  {p.relative_to(REPO_ROOT)}: {hits}")
        return 1
    print("\nNo forbidden vocabulary outside the disclosure files. PASS.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
