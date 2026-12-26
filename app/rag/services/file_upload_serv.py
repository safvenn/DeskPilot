from contextlib import contextmanager

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row

from app.mcp_server.database import get_connection
from app.rag.dependencies.fies_load import load_document


@contextmanager
def document_transaction():
    try:
        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                yield cursor
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "A document with this filename already exists") from None
    except psycopg.Error:
        raise HTTPException(503, "Document database unavailable") from None


def upload_document(filename, title, content, uploader, vector_store):
    try:
        pages = load_document(filename, content)
    except Exception:
        raise HTTPException(400, "Document has no readable text or is malformed") from None

    with document_transaction() as cursor:
        # The unique filename reserves the Qdrant source until indexing finishes.
        cursor.execute(
            """INSERT INTO public.documents (title, uploaded_user, filename)
               VALUES (%s, %s, %s)
               RETURNING id, title, uploaded_user, created_at, filename""",
            (title, uploader, filename),
        )
        record = cursor.fetchone()
        for page in pages:
            page.metadata.update(document_id=record["id"], title=title)
        try:
            vector_store.add_document(pages, filename)
        except Exception:
            # A later batch can fail after earlier batches were persisted.
            vector_store.delete(filename)
            raise
    return {**record, "status": "Successfully added documents to vector store"}


def list_documents():
    with document_transaction() as cursor:
        cursor.execute(
            """SELECT id, title, uploaded_user, created_at, filename
               FROM public.documents ORDER BY filename"""
        )
        return cursor.fetchall()


def delete_document(filename, vector_store):
    with document_transaction() as cursor:
        cursor.execute("DELETE FROM public.documents WHERE filename = %s RETURNING filename", (filename,))
        if not cursor.fetchone():
            raise HTTPException(404, "Document not found")
        # Roll back the metadata deletion if vector removal fails.
        vector_store.delete(filename)
