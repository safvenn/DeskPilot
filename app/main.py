from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.rag.injection import Vector_Store
from app.rag.routes.file_upload_route import router




app = FastAPI()
app.include_router(router)


@app.get("/")
def home():
    return {"msg": "running"}
