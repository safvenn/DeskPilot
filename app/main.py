from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.agent.agent import build_graph, create_llm
from app.agent.routes.agent_routes import router as agent_router
from app.rag.dependencies.injection import Vector_Store
from app.rag.dependencies.reranker import Reranker
from app.rag.dependencies.retireval import RAGRetriver
from app.rag.routes.file_upload_route import router
from app.auth.routes.auth_routes import router as auth_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Application startup: Initializing vector store and reranker...")
    app.state.reranker = Reranker()
    app.state.vector_store = Vector_Store()
    app.state.retriever = RAGRetriver(vectorstore=app.state.vector_store, reranker=app.state.reranker)
    app.state.llm = create_llm()

    try:
        app.state.graph = (
            build_graph(app.state.llm, app.state.retriever)
            if app.state.llm is not None
            else None
        )
        yield
    finally:
        app.state.graph = None
        if app.state.llm is not None:
            await app.state.llm.aclose()
        app.state.llm = None
        app.state.vector_store = None
        app.state.reranker = None
        app.state.retriever = None
        print("Application shutdown complete.")


app = FastAPI(lifespan=lifespan)
app.include_router(router)
app.include_router(agent_router)
app.include_router(auth_router)


@app.get("/")
def home():
    return {"msg": "running"}
