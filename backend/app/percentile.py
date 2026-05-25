"""Look up the percentile of a metric score against the synthetic reference
population, conditioned on Fitzpatrick band and age band.
"""

from __future__ import annotations

import sqlite3
from functools import lru_cache
from pathlib import Path

import bisect

REFPOP_METRICS = {
    "fine_lines": "fine_lines_score",
    "laxity": "laxity_score",
    "hyperpigmentation": "hyperpigmentation_score",
    "vascularity": "vascularity_score",
    "symmetry": "symmetry_score",
    "hairline": "hairline_score",
}


import httpx
from .config import SETTINGS


def _sorted_scores_supabase(column: str, fitz: str, age_band: str) -> tuple[int, ...]:
    url = SETTINGS.supabase_url.rstrip("/")
    key = SETTINGS.supabase_service_key
    if not url or not key:
        raise ValueError("Missing Supabase configuration")
        
    endpoint = f"{url}/rest/v1/reference_population"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
    }
    params = {
        "select": column,
        "fitzpatrick_band": f"eq.{fitz}",
        "age_band": f"eq.{age_band}",
        "order": f"{column}.asc"
    }
    
    all_rows = []
    limit = 1000
    offset = 0
    with httpx.Client(timeout=15.0) as client:
        while True:
            params["limit"] = limit
            params["offset"] = offset
            r = client.get(endpoint, headers=headers, params=params)
            r.raise_for_status()
            data = r.json()
            if not data:
                break
            all_rows.extend(data)
            if len(data) < limit:
                break
            offset += limit
            
    return tuple(row[column] for row in all_rows if column in row)


@lru_cache(maxsize=512)
def _sorted_scores(
    db_path: str, column: str, fitz: str, age_band: str
) -> tuple[int, ...]:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            return _sorted_scores_supabase(column, fitz, age_band)
        except Exception as exc:
            # Explicit offline fallback to SQLite
            pass

    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute(
            f"SELECT {column} FROM reference_population "
            f"WHERE fitzpatrick_band = ? AND age_band = ? ORDER BY {column}",
            (fitz, age_band),
        )
        return tuple(row[0] for row in cur.fetchall())
    finally:
        conn.close()


def percentile_for(
    db_path: Path, metric_key: str, score: int, fitz: str, age_band: str,
) -> float | None:
    """Return the percentile (0–100) of `score` within the matched ref-pop slice.

    Returns None if the metric is not numeric (vascularity is categorical and
    has no percentile) or if the slice is empty.
    """
    column = REFPOP_METRICS.get(metric_key)
    if column is None:
        return None
    scores = _sorted_scores(str(db_path), column, fitz, age_band)
    if not scores:
        return None
    # Position of `score` in the sorted list.
    pos = bisect.bisect_right(scores, score)
    return round(100.0 * pos / len(scores), 1)
