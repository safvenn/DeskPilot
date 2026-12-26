import datetime
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from app.auth.security import get_current_user
from app.rag.services.file_upload_serv import file_upload_services

router = APIRouter(tags=["files"])





class UploadResult(BaseModel):
    filename: str
    status: str


class FileList(BaseModel):
    files: list[str]
    total_files: int

class SearchHit(BaseModel):
    id: str | int
    score: float
    payload: dict | None
    rerank_score: float | None = None


def require_hr_admin(user=Depends(get_current_user)):
    if user.get("role") != "hr_admin":
        raise HTTPException(status_code=403, detail="HR admin access required")


router = APIRouter(
    prefix='/file',
    tags=['files'],
    dependencies=[Depends(require_hr_admin)],
)


UPLOAD_DIR = Path("data")

@router.post("/upload",response_model=UploadResult)
def upload_file(request:Request,file:UploadFile=File(...)):
    # Saves uploaded PDF/CSV to the uploads folder and starts the processing pipeline
    filename = str(file.filename)
    if any(p.is_file() for p in UPLOAD_DIR.rglob(filename)):
        raise HTTPException(detail="file already exits ",status_code = 404)

    upload_dir = UPLOAD_DIR / datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
    upload_dir.mkdir(parents=True, exist_ok=False)

    file_path = upload_dir / Path(file.filename).name
    
    
    
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        return file_upload_services(str(upload_dir),filename,request)
    except Exception as e:
        
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        file.file.close()
    
    
@router.get("/show",response_model=FileList)
def show_files():
    # Returns a list of all currently stored knowledge files on disk
    files = []
    directory = Path("data")

    for file in directory.rglob("*"):
        if file.is_file():
            print(file.name)
            files.append(file.name)
            
    return{
        "files":files,
        "total_files":len(files)
    }
    
@router.delete("/delete")
def delete_file(filename: str,request: Request):
    # Deletes the file from disk and deletes its chunk embeddings from ChromaDB

    vector_store = request.app.state.vector_store  # Access the vector store from the FastAPI app state

    for p in UPLOAD_DIR.rglob(filename):
        if p.is_file():
            directory = p.parent
            try:
                vector_store.delete(filename)
                shutil.rmtree(directory)
                
            except Exception as e:
                raise HTTPException(detail={e},status_code=404)
            return {
                'msg':f"{filename} deleted sucessfullyy.."}
        else:
            return{
                "msg":"No file Found"
            }
    

@router.get("/search", response_model=list[SearchHit])
def search(
    request: Request,
    query: str,
    initial_top_k: int = 30,
    final_top_k: int = 5,
    threshold: float | None = None,
):
    # Performs a hybrid search on the vector store and optionally reranks results using a neural model
    retriever = request.app.state.retriever
    results = retriever.retrive(query, initial_top_k, final_top_k, threshold)
    return results
