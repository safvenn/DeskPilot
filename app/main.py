import os
from contextlib import asynccontextmanager, nullcontext
from pathlib import Path
from weakref import WeakValueDictionary

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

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
from fastapi.responses import RedirectResponse



class FrontendFiles(StaticFiles):
    """Keep browser protections scoped to the UI so Swagger can load its own assets."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-cache"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "media-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Application startup: Initializing vector store and reranker...")
    app.state.reranker = Reranker()
    app.state.vector_store = Vector_Store()
    app.state.retriever = RAGRetriver(vectorstore=app.state.vector_store, reranker=app.state.reranker)
    transport = httpx.AsyncClient()

    try:
        app.state.llm = create_llm(http_async_client=transport)
        memory = postgres_memory(DATABASE_URL) if app.state.llm is not None else nullcontext()
        async with memory as saver:
            app.state.chat_locks = WeakValueDictionary()
            app.state.graph = build_graph(app.state.llm, saver) if saver is not None else None
            yield
    finally:
        app.state.graph = None
        await transport.aclose()
        app.state.llm = None
        app.state.vector_store.client.close()
        app.state.vector_store = None
        app.state.reranker = None
        app.state.retriever = None
        print("Application shutdown complete.")


app = FastAPI(lifespan=lifespan)
origins = os.getenv("DESKPILOT_CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.mount(
    "/frontend",
    FrontendFiles(directory=Path(__file__).resolve().parents[1] / "frontend2" / "public", html=True),
    name="frontend",
)
app.include_router(router)
app.include_router(agent_router)
app.include_router(approval_router)
app.include_router(auth_router)
app.include_router(voice_router)



@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse(url="/frontend/")