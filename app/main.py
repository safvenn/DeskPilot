from contextlib import asynccontextmanager, nullcontext
from weakref import WeakValueDictionary

from fastapi import FastAPI

from app.agent.core.graph import build_graph
from app.agent.core.llm import create_llm
from app.agent.memory.postgres import postgres_memory
from app.agent.routes.agent_routes import router as agent_router
from app.agent.routes.approval_routes import router as approval_router
from app.auth.routes.auth_routes import router as auth_router
from app.mcp_server.config import DATABASE_URL
from app.rag.dependencies.injection import Vector_Store
from app.rag.dependencies.reranker import Reranker
from app.rag.dependencies.retireval import RAGRetriver
from app.rag.routes.file_upload_route import router
from app.voice.routes.voice_routes import router as voice_router



@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Application startup: Initializing vector store and reranker...")
    app.state.reranker = Reranker()
    app.state.vector_store = Vector_Store()
    app.state.retriever = RAGRetriver(vectorstore=app.state.vector_store, reranker=app.state.reranker)
    app.state.llm = create_llm()

    try:
        memory = postgres_memory(DATABASE_URL) if app.state.llm is not None else nullcontext()
        async with memory as saver:
            app.state.chat_locks = WeakValueDictionary()
            app.state.graph = build_graph(app.state.llm, saver) if saver is not None else None
            yield
    finally:
        app.state.graph = None
        if app.state.llm is not None:
            await app.state.llm.aclose()
        app.state.llm = None
        app.state.vector_store.client.close()
        app.state.vector_store = None
        app.state.reranker = None
        app.state.retriever = None
        print("Application shutdown complete.")


app = FastAPI(lifespan=lifespan)
app.include_router(router)
app.include_router(agent_router)
app.include_router(approval_router)
app.include_router(auth_router)
app.include_router(voice_router)



@app.get("/")
def home():
    return {"msg": "running"}
