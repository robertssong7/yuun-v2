#!/usr/bin/env python3
"""Yuun v2 Supabase seeder — standard-library only (no httpx)."""
import os, json, sys, urllib.request, urllib.error
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent

def load_env():
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

def req(method, url, headers, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=60) as resp:
        raw = resp.read()
        return resp.status, raw

def main():
    load_env()
    supabase_url = os.environ.get("SUPABASE_URL")
    supabase_key = os.environ.get("SUPABASE_SERVICE_KEY")
    if not supabase_url or not supabase_key:
        print("ERROR: SUPABASE_URL or SUPABASE_SERVICE_KEY not set.")
        return 1

    jsonl_path = REPO_ROOT / "data" / "generated" / "reference_population.jsonl"
    if not jsonl_path.exists():
        print(f"ERROR: file not found: {jsonl_path}")
        return 1

    print("Reading synthetic profiles from JSONL...")
    rows = []
    with open(jsonl_path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    print(f"Loaded {len(rows):,} profiles.")

    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/reference_population"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=ignore-duplicates,return=minimal",
    }

    try:
        print("Clearing existing rows in reference_population...")
        req("DELETE", f"{endpoint}?id=neq.00000000-0000-0000-0000-000000000000", headers)
        print("Table cleared.")

        batch_size = 500
        total_batches = (len(rows) + batch_size - 1) // batch_size
        print(f"Uploading in {total_batches} batches of {batch_size}...")
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i + batch_size]
            req("POST", endpoint, headers, batch)
            print(f"  Batch {i // batch_size + 1}/{total_batches} ({len(batch)} rows) ok")
        print("Seeding completed.")

        print("\nVerification check...")
        ver_headers = {"apikey": supabase_key, "Authorization": f"Bearer {supabase_key}"}
        status, raw = req("GET", f"{endpoint}?select=id,fitzpatrick_band", ver_headers)
        data = json.loads(raw)
        total = len(data)
        print(f"Total rows in Supabase: {total} (expected 10000)")
        bands = {"I":0,"II":0,"III":0,"IV":0,"V":0,"VI":0}
        for r in data:
            b = r.get("fitzpatrick_band")
            if b in bands:
                bands[b] += 1
        print("Fitzpatrick distribution:")
        for b, c in sorted(bands.items()):
            pct = (c / total * 100) if total else 0
            print(f"  Band {b:<3}: {c:<5} ({pct:.1f}%)")
    except urllib.error.HTTPError as e:
        print(f"HTTP ERROR {e.code}: {e.read().decode()[:500]}")
        return 1
    except Exception as e:
        print(f"ERROR: {e}")
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
