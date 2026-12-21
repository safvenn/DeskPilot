import psycopg

from app.mcp_server.config import DATABASE_URL


def get_connection():
    return psycopg.connect(
        DATABASE_URL,
        sslmode="require",
        connect_timeout=10
    )
