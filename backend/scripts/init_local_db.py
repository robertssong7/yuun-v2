#!/usr/bin/env python3
"""Create or refresh the local SQLite mirror of the Yuun v2 schema.

The single-user pilot's persistence layer is SQLite at `data/yuun.db`.  The
canonical Supabase Postgres migration lives next door in
`backend/migrations/0001_init.sql`; this script applies the SQLite mirror in
`backend/migrations/0001_init.sqlite.sql`.

Re-running is safe: all DDL is `CREATE … IF NOT EXISTS`.
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = REPO_ROOT / "backend" / "migrations"
DEFAULT_DB_PATH = REPO_ROOT / "data" / "yuun.db"


def apply(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(MIGRATIONS_DIR.glob("*.sqlite.sql"))
    if not files:
        raise SystemExit(f"no *.sqlite.sql migrations under {MIGRATIONS_DIR}")
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript("PRAGMA foreign_keys = ON;")
        for f in files:
            conn.executescript(f.read_text())
            print(f"  [applied] {f.name}")
        conn.commit()
    finally:
        conn.close()
    print(f"sqlite db ready at {db_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    args = parser.parse_args()
    apply(Path(args.db))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
