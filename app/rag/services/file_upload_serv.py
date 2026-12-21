import shutil

from fastapi import HTTPException, Request

from app.rag.dependencies.fies_load import process_all_pdfs



# Ingestion Service: Connects file loading, semantic chunking, vector embedding, and ChromaDB storage.
def file_upload_services(directory:str,filename:str,request:Request):
    # Runs the ingestion pipeline: parses documents -> splits chunks -> generates embeddings -> saves to vector DB

    vector_store = request.app.state.vector_store  # Access the vector store from the FastAPI app state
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