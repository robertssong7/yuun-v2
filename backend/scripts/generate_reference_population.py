#!/usr/bin/env python3
"""Generate the 10,000-profile synthetic reference population for Yuun v2.

Design (per Section 4 of the build manifest):
  • Balanced across Fitzpatrick I–VI.
  • Balanced across age bands 18-25, 26-35, 36-45, 46-55, 56-65, 66+.
  • Balanced across gender presentation.
  • Six metric scores per profile: fine_lines, laxity, hyperpigmentation,
    vascularity, symmetry, hairline.  Score is 0-100 where 100 = least concern.

Scoring model:
  • Age is the strongest signal (older → more fine lines, more laxity, more
    hairline recession, mild vascularity drift).  Fitzpatrick is NOT used as a
    direct shift on any metric — the whole point of v2 is that scoring must
    behave sensibly across all six Fitzpatrick types.  A tiny per-Fitz mean
    offset (±2) is allowed only on hyperpigmentation to reflect that very
    light skin shows discrete spots more readily than very dark skin; this
    offset is small and the per-Fitz distribution is logged for fairness.
  • Per-profile noise is gaussian and clipped to [0, 100].

Outputs:
  • Always: `data/generated/reference_population.jsonl` (one JSON per line).
  • If --target sqlite:  truncates `reference_population` in the local SQLite
                         DB and re-inserts every row.
  • If --target supabase: inserts in 500-row batches via PostgREST using
                          SUPABASE_URL + SUPABASE_SERVICE_KEY.  Requires the
                          table to already exist (see migrations/0001_init.sql).

Per-Fitzpatrick fairness check logging is written to stdout and to
`docs/build-log.md` is appended by the caller (the script just prints).
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import random
import sqlite3
import statistics
import sys
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
GENERATED_DIR = DATA_DIR / "generated"
SQLITE_PATH = DATA_DIR / "yuun.db"

FITZ_BANDS = ["I", "II", "III", "IV", "V", "VI"]
AGE_BANDS = ["18-25", "26-35", "36-45", "46-55", "56-65", "66+"]
GENDERS = ["female", "male", "nonbinary"]

# Age midpoints used by the scoring model (years).
AGE_MIDPOINT = {
    "18-25": 21.5, "26-35": 30.5, "36-45": 40.5,
    "46-55": 50.5, "56-65": 60.5, "66+": 70.0,
}

# Tiny per-Fitzpatrick offset on hyperpigmentation only — kept small (≤2) so
# that no metric is meaningfully calibrated for lighter skin.
FITZ_HP_OFFSET = {"I": -2, "II": -1, "III": 0, "IV": 0, "V": 1, "VI": 2}


def _score_from_age(age: float, slope: float, intercept: float, noise: float, rng: random.Random) -> int:
    raw = intercept - slope * (age - 18.0) + rng.gauss(0.0, noise)
    return max(0, min(100, int(round(raw))))


def synthesize(fitz: str, age_band: str, gender: str, rng: random.Random) -> dict:
    """Return a single synthetic profile row.  Scores are 0-100, higher = better."""
    age = AGE_MIDPOINT[age_band]

    fine_lines = _score_from_age(age, slope=1.05, intercept=98.0, noise=5.0, rng=rng)
    laxity     = _score_from_age(age, slope=0.95, intercept=96.0, noise=5.5, rng=rng)
    hp_base    = _score_from_age(age, slope=0.55, intercept=92.0, noise=6.5, rng=rng)
    hyperpig   = max(0, min(100, hp_base + FITZ_HP_OFFSET[fitz]))
    # Vascularity: small age effect, large between-person variance.
    vascularity = _score_from_age(age, slope=0.20, intercept=85.0, noise=8.5, rng=rng)
    # Symmetry: essentially flat across age, dominated by per-person variance.
    symmetry   = _score_from_age(age, slope=0.05, intercept=84.0, noise=7.0, rng=rng)
    # Hairline: stronger age effect, also large variance.  EXPERIMENTAL metric.
    hair_slope = 1.20 if gender == "male" else 0.55
    hairline   = _score_from_age(age, slope=hair_slope, intercept=92.0, noise=8.0, rng=rng)

    return {
        "id": str(uuid.uuid4()),
        "fitzpatrick_band": fitz,
        "age_band": age_band,
        "gender_presentation": gender,
        "fine_lines_score": fine_lines,
        "laxity_score": laxity,
        "hyperpigmentation_score": hyperpig,
        "vascularity_score": vascularity,
        "symmetry_score": symmetry,
        "hairline_score": hairline,
    }


def build_population(n: int = 10_000, seed: int = 7) -> list[dict]:
    """Enumerate (fitz, age, gender) cells round-robin so the population is balanced."""
    cells = list(itertools.product(FITZ_BANDS, AGE_BANDS, GENDERS))
    random.Random(seed).shuffle(cells)
    rng = random.Random(seed + 1)
    rows: list[dict] = []
    for i in range(n):
        fitz, age_band, gender = cells[i % len(cells)]
        rows.append(synthesize(fitz, age_band, gender, rng))
    return rows


def write_jsonl(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(f"wrote {len(rows):,} rows -> {path}")


def write_sqlite(rows: list[dict], db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("DELETE FROM reference_population")
        conn.executemany(
            "INSERT INTO reference_population (id, fitzpatrick_band, age_band, "
            "gender_presentation, fine_lines_score, laxity_score, "
            "hyperpigmentation_score, vascularity_score, symmetry_score, "
            "hairline_score) VALUES (:id, :fitzpatrick_band, :age_band, "
            ":gender_presentation, :fine_lines_score, :laxity_score, "
            ":hyperpigmentation_score, :vascularity_score, :symmetry_score, "
            ":hairline_score)",
            rows,
        )
        conn.commit()
        n = conn.execute("SELECT COUNT(*) FROM reference_population").fetchone()[0]
    finally:
        conn.close()
    print(f"sqlite reference_population row count: {n}")


def write_supabase(rows: list[dict]) -> None:
    import httpx
    url = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_SERVICE_KEY"]
    endpoint = f"{url}/rest/v1/reference_population"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=ignore-duplicates,return=minimal",
    }
    with httpx.Client(timeout=60.0) as client:
        # Clear table first (DELETE without filter requires PostgREST escape hatch)
        client.delete(f"{endpoint}?id=neq.00000000-0000-0000-0000-000000000000", headers=headers)
        for i in range(0, len(rows), 500):
            batch = rows[i:i + 500]
            r = client.post(endpoint, headers=headers, json=batch)
            r.raise_for_status()
            print(f"  upserted batch {i // 500 + 1} ({len(batch)})")
    print(f"supabase reference_population: {len(rows)} rows inserted")


# ---------------------------------------------------------------------------
# Fairness check
# ---------------------------------------------------------------------------
METRIC_KEYS = [
    "fine_lines_score", "laxity_score", "hyperpigmentation_score",
    "vascularity_score", "symmetry_score", "hairline_score",
]


def fairness_report(rows: list[dict]) -> str:
    lines: list[str] = []
    lines.append(f"Total profiles: {len(rows)}")
    lines.append("")

    # Counts per axis
    def counts(key: str) -> dict[str, int]:
        c: dict[str, int] = {}
        for r in rows:
            c[r[key]] = c.get(r[key], 0) + 1
        return c

    lines.append("Counts per Fitzpatrick band:")
    for k, v in sorted(counts("fitzpatrick_band").items()):
        lines.append(f"  {k}: {v}")
    lines.append("")
    lines.append("Counts per age band:")
    for k, v in sorted(counts("age_band").items()):
        lines.append(f"  {k}: {v}")
    lines.append("")
    lines.append("Counts per gender presentation:")
    for k, v in sorted(counts("gender_presentation").items()):
        lines.append(f"  {k}: {v}")
    lines.append("")

    # Per-metric mean/stddev per Fitzpatrick band — flag drift > 8 points
    lines.append("Per-Fitzpatrick mean (stddev) per metric — fairness check:")
    header = "  metric                  | " + " | ".join(f"{f:>11}" for f in FITZ_BANDS)
    lines.append(header)
    lines.append("  " + "-" * (len(header) - 2))
    flags: list[str] = []
    for metric in METRIC_KEYS:
        per_fitz_means: dict[str, float] = {}
        per_fitz_stds: dict[str, float] = {}
        for f in FITZ_BANDS:
            vals = [r[metric] for r in rows if r["fitzpatrick_band"] == f]
            per_fitz_means[f] = statistics.mean(vals)
            per_fitz_stds[f] = statistics.pstdev(vals)
        cells = " | ".join(f"{per_fitz_means[f]:5.1f}({per_fitz_stds[f]:4.1f})" for f in FITZ_BANDS)
        lines.append(f"  {metric:<23} | {cells}")
        spread = max(per_fitz_means.values()) - min(per_fitz_means.values())
        if spread > 8.0:
            flags.append(f"  ⚠ {metric}: per-Fitz mean spread = {spread:.1f} (> 8.0)")
    lines.append("")
    if flags:
        lines.append("FAIRNESS FLAGS (per-Fitz mean spread > 8):")
        lines.extend(flags)
    else:
        lines.append("Fairness check: PASS — no metric drifts > 8 points across Fitzpatrick bands.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("-n", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--target", choices=["sqlite", "supabase", "none"], default="sqlite")
    parser.add_argument("--report", default=str(GENERATED_DIR / "fairness_report.txt"))
    args = parser.parse_args()

    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    rows = build_population(args.n, args.seed)
    write_jsonl(rows, GENERATED_DIR / "reference_population.jsonl")

    if args.target == "sqlite":
        write_sqlite(rows, SQLITE_PATH)
    elif args.target == "supabase":
        write_supabase(rows)
    elif args.target == "none":
        pass

    report = fairness_report(rows)
    print()
    print(report)
    Path(args.report).write_text(report + "\n")
    print(f"\nreport written to {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
