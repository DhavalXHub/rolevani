"""Apply new files from migrations/ in order. Usage: python migrate.py (reads MIGRATION_DATABASE_URL)."""
import os
from pathlib import Path

import psycopg


def migrate(url):
    applied = []
    with psycopg.connect(url) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(7240917)")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz DEFAULT now())"
        )
        done = {row[0] for row in connection.execute("SELECT name FROM schema_migrations")}
        for path in sorted((Path(__file__).parent / "migrations").glob("*.sql")):
            if path.name not in done:
                connection.execute(path.read_text(encoding="utf-8"))
                connection.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
                applied.append(path.name)
    return applied


if __name__ == "__main__":
    print("applied:", migrate(os.environ["MIGRATION_DATABASE_URL"]) or "nothing new")
