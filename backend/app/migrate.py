"""Apply migrations/*.sql in name order, once, under a PostgreSQL advisory lock.

Each file runs in its own transaction and is recorded in schema_migrations.
Never edit a file that has been applied; add a new one. Migrations are not
reverted when a release is rolled back, so keep them backward compatible with
the previous release (add columns, do not rename or drop them in one step).
"""

import os
from pathlib import Path

# Any constant shared by every replica of this app.
LOCK = 724_531_001
MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def run():
    url = os.getenv("DATABASE_URL")
    if not url:
        print("migrate: DATABASE_URL is not set; skipping migrations", flush=True)
        return
    import psycopg

    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute("SELECT pg_advisory_lock(%s)", (LOCK,))
        try:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                " name text PRIMARY KEY,"
                " applied_at timestamptz NOT NULL DEFAULT now())"
            )
            applied = {
                row[0]
                for row in connection.execute("SELECT name FROM schema_migrations")
            }
            for path in sorted(MIGRATIONS.glob("*.sql")):
                if path.name in applied:
                    continue
                with connection.transaction():
                    connection.execute(path.read_text(encoding="utf-8"))
                    connection.execute(
                        "INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,)
                    )
                print(f"migrate: applied {path.name}", flush=True)
        finally:
            connection.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
