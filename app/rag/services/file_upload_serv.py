import ntpath
import shutil
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path, PureWindowsPath
from threading import Lock
from typing import BinaryIO

from fastapi import HTTPException
from langchain_community.document_loaders import CSVLoader
from app.rag.reranker import Reranker
from app.rag.injection import Vector_Store, ingestion


vector_store = Vector_Store()



# Ingestion Service: Connects file loading, semantic chunking, vector embedding, and ChromaDB storage.
from fastapi import Request,HTTPException
from app.rag.services.fies_load import process_all_pdfs

import shutil

def file_upload_services(directory:str,filename:str):
    # Runs the ingestion pipeline: parses documents -> splits chunks -> generates embeddings -> saves to vector DB
    try:
        documents = process_all_pdfs(directory)

        if vector_store:

            vector_store.add_document(documents,filename)

        
        return {
                    "filename": filename,
                    "status": "Successfully added documents to vector store"
                }
    except Exception as e:
        shutil.rmtree(directory)
        raise HTTPException(detail=f"Failed to upload to Vector DB: {e}",status_code=400)