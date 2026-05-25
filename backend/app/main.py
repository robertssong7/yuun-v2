"""Yuun v2 FastAPI app."""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import me, recommend, scan, sessions
from .config import SETTINGS


def create_app() -> FastAPI:
    app = FastAPI(
        title="Yuun v2 API",
        description="Personal pilot — single-user, token-gated. "
                    "Wellness/self-tracking only. Not a diagnostic device.",
        version="2.0.0",
    )
    # Permissive CORS for the pilot — the frontend deployment URL is the
    # only realistic origin in practice.
    cors_origins = os.environ.get("CORS_ORIGINS", "*").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=False,
    )

    app.include_router(me.router)
    app.include_router(scan.router)
    app.include_router(sessions.router)
    app.include_router(recommend.router)

    @app.get("/api/admin/seed_supabase")
    def seed_supabase() -> dict:
        import httpx
        import json
        from pathlib import Path
        import os

        try:
            # 1. Load reference population from local JSONL
            jsonl_path = SETTINGS.sqlite_path.parent / "generated" / "reference_population.jsonl"
            if not jsonl_path.exists():
                return {"ok": False, "error": f"JSONL path {jsonl_path} does not exist"}
            
            rows = []
            with open(jsonl_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        rows.append(json.loads(line))
            
            # 2. Configure HTTP client
            url = SETTINGS.supabase_url.rstrip("/")
            key = SETTINGS.supabase_service_key
            if not url or not key:
                return {"ok": False, "error": "Missing SUPABASE_URL or SUPABASE_SERVICE_KEY"}
            
            endpoint = f"{url}/rest/v1/reference_population"
            headers = {
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Prefer": "resolution=ignore-duplicates,return=minimal",
            }
            
            # 3. Clear table and upload
            with httpx.Client(timeout=60.0) as client:
                # Clear existing
                del_res = client.delete(f"{endpoint}?id=neq.00000000-0000-0000-0000-000000000000", headers=headers)
                del_res.raise_for_status()
                
                # Insert batches
                for i in range(0, len(rows), 500):
                    batch = rows[i:i + 500]
                    post_res = client.post(endpoint, headers=headers, json=batch)
                    post_res.raise_for_status()
            
            # 4. Verify insertion
            headers_ver = {
                "apikey": key,
                "Authorization": f"Bearer {key}",
            }
            with httpx.Client(timeout=60.0) as client:
                ver_res = client.get(f"{endpoint}?select=id,fitzpatrick_band", headers=headers_ver)
                ver_res.raise_for_status()
                data = ver_res.json()
            
            total_count = len(data)
            bands = {"I": 0, "II": 0, "III": 0, "IV": 0, "V": 0, "VI": 0}
            for r in data:
                b = r.get("fitzpatrick_band")
                if b in bands:
                    bands[b] += 1
            
            return {
                "ok": True,
                "total_rows": total_count,
                "fitzpatrick_distribution": bands,
                "status": "Seeding completed successfully"
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}

    @app.get("/api/health")
    def health() -> dict:
        return {
            "ok": True,
            "llm_enabled": SETTINGS.llm_enabled,
            "model": SETTINGS.tokenrouter_model,
        }

    @app.get("/")
    def root() -> dict:
        return {"app": "yuun-v2", "scope": "personal-pilot"}

    return app


app = create_app()
