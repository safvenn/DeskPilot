from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.rag.dependencies.injection import Vector_Store
from app.rag.dependencies.reranker import Reranker
from app.rag.dependencies.retireval import RAGRetriver
from app.rag.routes.file_upload_route import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Application startup: Initializing vector store and reranker...")
    app.state.reranker = Reranker()
    app.state.vector_store = Vector_Store()
    app.state.retriever = RAGRetriver(vectorstore=app.state.vector_store, reranker=app.state.reranker)

    yield

    app.state.vector_store = None
    app.state.reranker = None
    app.state.retriever = None
    print("Application shutdown complete.")


app = FastAPI(lifespan=lifespan)
app.include_router(router)


@app.get("/")
def home():
    return {"msg": "running"}
