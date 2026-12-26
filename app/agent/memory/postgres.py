import asyncio
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


class ChatSaver(PostgresSaver):
    """Run checkpoint I/O off the event loop, including on Windows Proactor loops."""

    def __init__(self, pool):
        super().__init__(pool)
        # Leave a connection available for checkpoint reads and writes.
        self._approval_slots = asyncio.Semaphore(pool.max_size - 1)

    @asynccontextmanager
    async def approval_lock(self, thread_id):
        """Serialize resume attempts across workers, only while processing a decision."""
        async with self._approval_slots:
            conn = await asyncio.to_thread(self.conn.getconn)
            try:
                def acquire():
                    conn.execute("BEGIN")
                    return conn.execute(
                        "SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0)) AS acquired",
                        ("deskpilot:approval:" + thread_id,),
                    ).fetchone()["acquired"]

                yield await asyncio.to_thread(acquire)
            finally:
                try:
                    await asyncio.to_thread(conn.rollback)
                finally:
                    self.conn.putconn(conn)

    async def aget_tuple(self, config):
        return await asyncio.to_thread(self.get_tuple, config)

    async def aput(self, config, checkpoint, metadata, new_versions):
        return await asyncio.to_thread(self.put, config, checkpoint, metadata, new_versions)

    async def aput_writes(self, config, writes, task_id, task_path=""):
        await asyncio.to_thread(self.put_writes, config, writes, task_id, task_path)

    async def adelete_thread(self, thread_id):
        await asyncio.to_thread(self.delete_thread, thread_id)

    async def alist(self, config, **kwargs):
        for item in await asyncio.to_thread(lambda: list(self.list(config, **kwargs))):
            yield item


def _configure(conn):
    # Session setting so checkpoint tables stay out of Supabase's public schema.
    conn.execute("SET search_path TO deskpilot_memory")


def _setup(pool):
    with pool.connection() as conn:
        # Serialize migrations across workers. Some migrations require autocommit.
        conn.execute("SELECT pg_advisory_lock(74182915)")
        try:
            conn.execute("CREATE SCHEMA IF NOT EXISTS deskpilot_memory")
            if conn.execute("SELECT current_schema() AS name").fetchone()["name"] != "deskpilot_memory":
                raise RuntimeError("PostgreSQL session did not retain the checkpoint schema")
            PostgresSaver(conn).setup()
        finally:
            conn.execute("SELECT pg_advisory_unlock(74182915)")


@asynccontextmanager
async def postgres_memory(database_url: str, *, sslmode="require"):
    if conninfo_to_dict(database_url).get("port") == "6543":
        raise ValueError("Use the Supabase session pooler or direct URL for chat memory")
    pool = ConnectionPool(
        database_url,
        open=False,
        min_size=1,
        max_size=4,
        configure=_configure,
        check=ConnectionPool.check_connection,
        kwargs={
            "autocommit": True,
            "prepare_threshold": None,
            "row_factory": dict_row,
            "connect_timeout": 10,
            "sslmode": sslmode,
        },
    )
    try:
        await asyncio.to_thread(pool.open, wait=True, timeout=15)
        await asyncio.to_thread(_setup, pool)
        yield ChatSaver(pool)
    finally:
        await asyncio.to_thread(pool.close)
