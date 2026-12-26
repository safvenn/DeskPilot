"""Apply DeskPilot database migrations to an existing Supabase project.

This project expects the HR/IT tables provisioned by the original application.
This script checks for that schema, then applies the committed migrations in a
single transaction. It never seeds employee data.
"""

from pathlib import Path
import os

import psycopg


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_TABLES = {
    "departments",
    "roles",
    "employees",
    "leave_types",
    "leave_balances",
    "leave_requests",
    "it_assets",
    "tickets",
    "ticket_comments",
    "audit_logs",
}
MIGRATIONS = (
    ROOT / "supabase/migrations/20261221105226_harden_deskpilot_access.sql",
    ROOT / "supabase/migrations/20261225120000_rag_documents.sql",
)


def main() -> int:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Set DATABASE_URL to the target Supabase PostgreSQL connection string.")

    with psycopg.connect(database_url, sslmode="require") as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
            )
            existing = {row[0] for row in cursor.fetchall()}
            missing = sorted(REQUIRED_TABLES - existing)
            if missing:
                raise SystemExit(
                    "HR/IT baseline tables are missing: "
                    + ", ".join(missing)
                    + ". Provision the application's existing baseline schema first."
                )

            if "documents" in existing:
                print("RAG documents table already exists; skipping its create-table migration.")

            for migration in MIGRATIONS:
                if migration.name == "20261225120000_rag_documents.sql" and "documents" in existing:
                    continue
                cursor.execute(migration.read_text(encoding="utf-8"))
                print(f"Applied {migration.relative_to(ROOT)}")

    print("Database migrations committed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
