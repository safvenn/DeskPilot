from pathlib import PureWindowsPath

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile

from app.auth.dependencies import get_current_user, require_hr_admin
from app.rag.schemas.file_upload_schema import FileList, SearchHit, UploadResult
from app.rag.services.file_upload_serv import delete_document, list_documents, upload_document

router = APIRouter(prefix="/file", tags=["files"], dependencies=[Depends(require_hr_admin)])


@router.post("/upload", response_model=UploadResult)
def upload_file(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(None, max_length=255),
    user=Depends(get_current_user),
):
    filename = file.filename or ""
    path = PureWindowsPath(filename)
    if not filename.strip() or path.name != filename or ":" in filename or "\x00" in filename:
        raise HTTPException(400, "Invalid filename")
    if path.suffix.lower() not in {".pdf", ".csv"}:
        raise HTTPException(415, "Expected PDF or CSV")
    title = (title or "").strip() or path.stem.strip()
    if not title or "\x00" in title:
        raise HTTPException(400, "Invalid document title")
    return upload_document(
        filename, title, file.file.read(), user["user"].id, request.app.state.vector_store
    )


@router.get("/show", response_model=FileList)
def show_files():
    documents = list_documents()
    return {"documents": documents, "files": [doc["filename"] for doc in documents],
            "total_files": len(documents)}


@router.delete("/delete")
def delete_file(filename: str, request: Request):
    delete_document(filename, request.app.state.vector_store)
    return {"msg": "Document deleted"}


@router.get("/search", response_model=list[SearchHit])
def search(
    request: Request,
    query: str,
    initial_top_k: int = Query(30, ge=1),
    final_top_k: int = Query(5, ge=1),
    threshold: float | None = None,
):
    # Performs a hybrid search on the vector store and optionally reranks results using a neural model
    retriever = request.app.state.retriever
    results = retriever.retrive(query, initial_top_k, final_top_k, threshold)
    return results
