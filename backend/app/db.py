"""Yuun database repository layer.

Supports Supabase PostgreSQL by default via PostgREST HTTP APIs,
falling back to the local SQLite offline mirror when database credentials
are not supplied.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
import httpx
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from .config import SETTINGS


# ---------------------------------------------------------------------------
# Supabase PostgREST Connection Helper
# ---------------------------------------------------------------------------

def _supabase_request(
    method: str, path: str, json_data: Any = None, params: Any = None
) -> Any:
    url = SETTINGS.supabase_url.rstrip("/")
    key = SETTINGS.supabase_service_key
    endpoint = f"{url}/rest/v1/{path}"
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
    }
    with httpx.Client(timeout=15.0) as client:
        r = client.request(method, endpoint, json=json_data, params=params, headers=headers)
        r.raise_for_status()
        if r.status_code == 204:
            return None
        return r.json()


# ---------------------------------------------------------------------------
# Local SQLite Mirror Connection Helper (Offline Fallback)
# ---------------------------------------------------------------------------

def _connect() -> sqlite3.Connection:
    SETTINGS.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(SETTINGS.sqlite_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def cursor() -> Iterator[sqlite3.Cursor]:
    conn = _connect()
    try:
        yield conn.cursor()
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Pilot user (single row — the one person using the pilot)
# ---------------------------------------------------------------------------

def get_pilot_user() -> Optional[dict[str, Any]]:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            res = _supabase_request(
                "GET", "pilot_user",
                params={"select": "*", "order": "created_at.asc", "limit": "1"}
            )
            return res[0] if res else None
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    with cursor() as cur:
        row = cur.execute(
            "SELECT * FROM pilot_user ORDER BY created_at ASC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def upsert_pilot_user(profile: dict[str, Any]) -> dict[str, Any]:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            existing = get_pilot_user()
            if existing is None:
                new_id = str(uuid.uuid4())
                payload = {
                    "id": new_id,
                    "display_name": profile.get("display_name"),
                    "fitzpatrick_band": profile.get("fitzpatrick_band"),
                    "age_band": profile.get("age_band"),
                    "gender_presentation": profile.get("gender_presentation"),
                    "onboarding_complete": bool(profile.get("onboarding_complete", False)),
                }
                _supabase_request("POST", "pilot_user", json_data=payload)
            else:
                payload = {}
                for field in ["display_name", "fitzpatrick_band", "age_band", "gender_presentation"]:
                    if field in profile and profile[field] is not None:
                        payload[field] = profile[field]
                if "onboarding_complete" in profile:
                    payload["onboarding_complete"] = bool(profile["onboarding_complete"])
                payload["updated_at"] = "now()"
                _supabase_request(
                    "PATCH", "pilot_user", json_data=payload,
                    params={"id": f"eq.{existing['id']}"}
                )
            return get_pilot_user()  # type: ignore[return-value]
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    existing = get_pilot_user()
    if existing is None:
        new_id = str(uuid.uuid4())
        with cursor() as cur:
            cur.execute(
                "INSERT INTO pilot_user (id, display_name, fitzpatrick_band, "
                "age_band, gender_presentation, onboarding_complete) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    new_id, profile.get("display_name"),
                    profile.get("fitzpatrick_band"), profile.get("age_band"),
                    profile.get("gender_presentation"),
                    int(bool(profile.get("onboarding_complete", False))),
                ),
            )
        return get_pilot_user()  # type: ignore[return-value]
    with cursor() as cur:
        cur.execute(
            "UPDATE pilot_user SET "
            "display_name = COALESCE(?, display_name), "
            "fitzpatrick_band = COALESCE(?, fitzpatrick_band), "
            "age_band = COALESCE(?, age_band), "
            "gender_presentation = COALESCE(?, gender_presentation), "
            "onboarding_complete = ?, "
            "updated_at = datetime('now') WHERE id = ?",
            (
                profile.get("display_name"), profile.get("fitzpatrick_band"),
                profile.get("age_band"), profile.get("gender_presentation"),
                int(bool(profile.get("onboarding_complete",
                                     existing["onboarding_complete"]))),
                existing["id"],
            ),
        )
    return get_pilot_user()  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Sessions + metric readings + recommendations
# ---------------------------------------------------------------------------

def create_session(user_id: str, quality: dict[str, Any],
                   image_path: Optional[str] = None) -> str:
    sid = str(uuid.uuid4())
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            payload = {
                "id": sid,
                "user_id": user_id,
                "image_storage_path": image_path,
                "capture_quality_score": quality["score"],
                "capture_quality_brightness": quality["brightness"],
                "capture_quality_evenness": quality["evenness"],
                "capture_quality_sharpness": quality["sharpness"],
                "capture_quality_face_detected": bool(quality["face_detected"]),
                "capture_quality_face_frontality": quality["face_frontality"],
                "capture_quality_resolution": quality["resolution_pixels"],
                "capture_quality_rejected": bool(quality["rejected"]),
                "capture_quality_reasons": quality["reasons"],
            }
            _supabase_request("POST", "sessions", json_data=payload)
            return sid
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    with cursor() as cur:
        cur.execute(
            "INSERT INTO sessions (id, user_id, image_storage_path, "
            "capture_quality_score, capture_quality_brightness, "
            "capture_quality_evenness, capture_quality_sharpness, "
            "capture_quality_face_detected, capture_quality_face_frontality, "
            "capture_quality_resolution, capture_quality_rejected, "
            "capture_quality_reasons) VALUES "
            "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                sid, user_id, image_path,
                quality["score"], quality["brightness"], quality["evenness"],
                quality["sharpness"], int(bool(quality["face_detected"])),
                quality["face_frontality"], quality["resolution_pixels"],
                int(bool(quality["rejected"])),
                json.dumps(quality["reasons"]),
            ),
        )
    return sid


def insert_metric_readings(session_id: str, metrics: list[dict[str, Any]]) -> None:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            payloads = []
            for m in metrics:
                payloads.append({
                    "id": str(uuid.uuid4()),
                    "session_id": session_id,
                    "metric_key": m["key"],
                    "score": m.get("score"),
                    "category": m.get("category"),
                    "percentile": m.get("percentile"),
                    "confidence": m["confidence"],
                    "label": m["label"],
                    "detail": m.get("detail", {}),
                })
            _supabase_request("POST", "metric_readings", json_data=payloads)
            return
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    with cursor() as cur:
        for m in metrics:
            cur.execute(
                "INSERT INTO metric_readings (id, session_id, metric_key, "
                "score, category, percentile, confidence, label, detail) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    str(uuid.uuid4()), session_id, m["key"],
                    m.get("score"), m.get("category"), m.get("percentile"),
                    m["confidence"], m["label"], json.dumps(m.get("detail", {})),
                ),
            )


def insert_recommendation(session_id: str, text: str, model: str) -> None:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            payload = {
                "id": str(uuid.uuid4()),
                "session_id": session_id,
                "text": text,
                "model": model,
            }
            _supabase_request("POST", "recommendations", json_data=payload)
            return
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    with cursor() as cur:
        cur.execute(
            "INSERT INTO recommendations (id, session_id, text, model) "
            "VALUES (?, ?, ?, ?)",
            (str(uuid.uuid4()), session_id, text, model),
        )


def list_sessions(user_id: str, limit: int = 90) -> list[dict[str, Any]]:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            res = _supabase_request(
                "GET", "sessions",
                params={
                    "select": "*,metric_readings(id)",
                    "user_id": f"eq.{user_id}",
                    "order": "captured_at.desc",
                    "limit": str(limit),
                }
            )
            out: list[dict[str, Any]] = []
            for r in res:
                d = dict(r)
                readings = d.pop("metric_readings", [])
                d["metric_count"] = len(readings)
                out.append(d)
            return out
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    with cursor() as cur:
        rows = cur.execute(
            "SELECT s.*, COUNT(m.id) AS metric_count FROM sessions s "
            "LEFT JOIN metric_readings m ON m.session_id = s.id "
            "WHERE s.user_id = ? GROUP BY s.id "
            "ORDER BY s.captured_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    out_sqlite: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["capture_quality_reasons"] = json.loads(d["capture_quality_reasons"])
        out_sqlite.append(d)
    return out_sqlite


def get_session_detail(session_id: str) -> Optional[dict[str, Any]]:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            sessions = _supabase_request(
                "GET", "sessions",
                params={"select": "*", "id": f"eq.{session_id}"}
            )
            if not sessions:
                return None
            session = sessions[0]

            metrics = _supabase_request(
                "GET", "metric_readings",
                params={
                    "select": "*",
                    "session_id": f"eq.{session_id}",
                    "order": "metric_key",
                }
            )

            recs = _supabase_request(
                "GET", "recommendations",
                params={
                    "select": "*",
                    "session_id": f"eq.{session_id}",
                    "order": "created_at.desc",
                    "limit": "1",
                }
            )
            rec = recs[0] if recs else None

            return {
                "session": session,
                "metrics": metrics,
                "recommendation": rec,
            }
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    with cursor() as cur:
        session_row = cur.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,),
        ).fetchone()
        if session_row is None:
            return None
        metrics_rows = cur.execute(
            "SELECT * FROM metric_readings WHERE session_id = ? ORDER BY metric_key",
            (session_id,),
        ).fetchall()
        rec_row = cur.execute(
            "SELECT text, model, created_at FROM recommendations "
            "WHERE session_id = ? ORDER BY created_at DESC LIMIT 1",
            (session_id,),
        ).fetchone()
    s = dict(session_row)
    s["capture_quality_reasons"] = json.loads(s["capture_quality_reasons"])
    out_metrics = []
    for m in metrics_rows:
        md = dict(m)
        md["detail"] = json.loads(md["detail"])
        out_metrics.append(md)
    return {
        "session": s,
        "metrics": out_metrics,
        "recommendation": dict(rec_row) if rec_row else None,
    }


def metric_trend(user_id: str, metric_key: str, limit: int = 90) -> list[dict[str, Any]]:
    if SETTINGS.supabase_url and SETTINGS.supabase_service_key:
        try:
            res = _supabase_request(
                "GET", "sessions",
                params={
                    "select": "captured_at,capture_quality_score,metric_readings(score,category,percentile,confidence,label)",
                    "user_id": f"eq.{user_id}",
                    "order": "captured_at.asc",
                    "limit": str(limit),
                }
            )
            out: list[dict[str, Any]] = []
            for r in res:
                readings = r.get("metric_readings", [])
                for m in readings:
                    out.append({
                        "captured_at": r["captured_at"],
                        "capture_quality_score": r["capture_quality_score"],
                        "score": m.get("score"),
                        "category": m.get("category"),
                        "percentile": m.get("percentile"),
                        "confidence": m.get("confidence"),
                        "label": m.get("label"),
                    })
            return out
        except Exception as exc:
            # Fallback to local SQLite mirror
            pass

    with cursor() as cur:
        rows = cur.execute(
            "SELECT s.captured_at, s.capture_quality_score, m.score, "
            "m.category, m.percentile, m.confidence, m.label "
            "FROM sessions s JOIN metric_readings m ON m.session_id = s.id "
            "WHERE s.user_id = ? AND m.metric_key = ? "
            "ORDER BY s.captured_at ASC LIMIT ?",
            (user_id, metric_key, limit),
        ).fetchall()
    return [dict(r) for r in rows]
