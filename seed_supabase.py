#!/usr/bin/env python3
"""Yuun v2 Production Supabase Seeding Script.

This script programmatically seeds the 10,000 synthetic profiles generated 
for the reference population into the production Supabase database.

Usage:
    python3 seed_supabase.py
"""

import os
import json
import httpx
from pathlib import Path

# Load settings from .env file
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

def main():
    load_env()
    
    supabase_url = os.environ.get("SUPABASE_URL")
    supabase_key = os.environ.get("SUPABASE_SERVICE_KEY")
    
    if not supabase_url or not supabase_key:
        print("❌ Error: SUPABASE_URL or SUPABASE_SERVICE_KEY not found in environment or .env file.")
        return 1

    jsonl_path = REPO_ROOT / "data" / "generated" / "reference_population.jsonl"
    if not jsonl_path.exists():
        print(f"❌ Error: Synthetic profiles file not found at {jsonl_path}")
        return 1

    print("📖 Reading synthetic profiles from JSONL...")
    rows = []
    with open(jsonl_path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

    print(f"✅ Loaded {len(rows):,} profiles.")
    print("🚀 Connecting to Supabase...")
    
    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/reference_population"
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=ignore-duplicates,return=minimal",
    }

    try:
        with httpx.Client(timeout=60.0) as client:
            # 1. Clear existing records in Supabase
            print("🧹 Clearing existing records in Supabase reference_population table...")
            del_res = client.delete(f"{endpoint}?id=neq.00000000-0000-0000-0000-000000000000", headers=headers)
            del_res.raise_for_status()
            print("✅ Table cleared.")

            # 2. Upload in batches of 500
            batch_size = 500
            print("📤 Uploading synthetic profiles in batches of 500...")
            for i in range(0, len(rows), batch_size):
                batch = rows[i:i + batch_size]
                print(f"   Batch {i // batch_size + 1}/{len(rows) // batch_size} ({len(batch)} rows)...")
                post_res = client.post(endpoint, headers=headers, json=batch)
                post_res.raise_for_status()
                
            print("🎉 Seeding completed successfully!")

            # 3. Verification check
            print("\n🔍 Running Verification Check...")
            headers_ver = {
                "apikey": supabase_key,
                "Authorization": f"Bearer {supabase_key}",
            }
            ver_res = client.get(f"{endpoint}?select=id,fitzpatrick_band", headers=headers_ver)
            ver_res.raise_for_status()
            data = ver_res.json()

            total_count = len(data)
            print(f"📈 Total Rows in Supabase: {total_count} (Expected: 10,000)")

            bands = {"I": 0, "II": 0, "III": 0, "IV": 0, "V": 0, "VI": 0}
            for r in data:
                b = r.get("fitzpatrick_band")
                if b in bands:
                    bands[b] += 1

            print("\nFitzpatrick Bands Distribution:")
            for b, count in sorted(bands.items()):
                pct = (count / total_count) * 100
                bar = "█" * int(pct // 2)
                print(f"  Band {b:<3}: {count:<5} ({pct:.1f}%) {bar}")

    except Exception as e:
        print(f"❌ Network/API Error: {e}")
        return 1

    return 0

if __name__ == "__main__":
    import sys
    sys.exit(main())
