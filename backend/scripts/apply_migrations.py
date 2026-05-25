#!/usr/bin/env python3
"""Apply yuun-v2 migrations.

Strategy:
  1. Validate every .sql in backend/migrations/ with pglast (libpg_query) so we
     know they're well-formed Postgres before we try to apply them.
  2. If a DB connection is available, apply them.  Connection sources, in order:
       a. DATABASE_URL env var (full URI).
       b. SUPABASE_DB_URL env var (full URI).
       c. SUPABASE_DB_PASSWORD + SUPABASE_URL — construct the Supavisor pooler
          DSN for the project (aws-1-<region>).
  3. If no connection is available, print a clear instruction block and exit 0
     — the migrations are still validated, just deferred.

This script is intentionally idempotent.  Migrations themselves use
`CREATE … IF NOT EXISTS` so re-running is safe.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import pglast

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def validate(sql_text: str, filename: str) -> None:
    """Parse SQL through libpg_query.  Raises on a Postgres grammar error."""
    pglast.parse_sql(sql_text)
    print(f"  [validated] {filename}")


def find_dsn() -> str | None:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    if os.environ.get("SUPABASE_DB_URL"):
        return os.environ["SUPABASE_DB_URL"]
    pwd = os.environ.get("SUPABASE_DB_PASSWORD")
    url = os.environ.get("SUPABASE_URL")
    if pwd and url:
        ref = urlparse(url).hostname.split(".")[0]  # type: ignore[union-attr]
        # Newer projects live on the aws-1 pooler; us-east-2 is verified for
        # this build's project.  Override with SUPABASE_POOLER_HOST if needed.
        host = os.environ.get(
            "SUPABASE_POOLER_HOST", "aws-1-us-east-2.pooler.supabase.com"
        )
        return f"postgresql://postgres.{ref}:{pwd}@{host}:6543/postgres?sslmode=require"
    return None


def apply(dsn: str, sql_text: str, filename: str) -> None:
    import psycopg

    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql_text)
    print(f"  [applied]   {filename}")


def main() -> int:
    if not MIGRATIONS_DIR.is_dir():
        print(f"no migrations directory at {MIGRATIONS_DIR}", file=sys.stderr)
        return 1

    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not files:
        print("no .sql files found", file=sys.stderr)
        return 1

    print(f"validating {len(files)} migration(s) ...")
    for f in files:
        validate(f.read_text(), f.name)

    dsn = find_dsn()
    if not dsn:
        print()
        print("─" * 64)
        print("no DB credentials in env (DATABASE_URL / SUPABASE_DB_URL /")
        print("SUPABASE_DB_PASSWORD).  migrations validated but NOT applied.")
        print()
        print("to apply, either:")
        print("  • set DATABASE_URL=… and re-run this script, or")
        print("  • paste the contents of backend/migrations/0001_init.sql into")
        print("    your Supabase project's SQL editor and run.")
        print("─" * 64)
        return 0

    print(f"applying to: {dsn.split('@')[-1].split('?')[0]}")
    for f in files:
        apply(dsn, f.read_text(), f.name)
    print("done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
