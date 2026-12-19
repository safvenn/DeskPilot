from fastapi import FastAPI
from fastapi import UploadFile, File
from app.rag.injection import Vector_Store,ingestion
import os

app =FastAPI()

vector_store = Vector_Store()

@app.get("/")
def home():
    return{
        "msg":"rinning"
    }


@app.post("/upload")
def upload_file(file: UploadFile = File(...)):
    # Save the uploaded file to a temporary location
    

    # Call the injection function to process the uploaded file
    docs = ingestion(file.file)

    try:
        # Add the processed documents to the vector store
        vector_store.add_document(docs, filename=file.filename)
    except Exception as e:
        print(f"Error occurred while adding document: {e}")

    # Clean up the temporary file
    

    return {"filename": file.filename, "status": "processed"}



@app.delete("/delete")
def delete_file(filename: str):

    vector_store = Vector_Store()

    if vector_store:
            try:
                vector_store.delete(filename)
                #shutil.rmtree(directory)
                #bm25_index.load_from_collection(vector_store.collection)
            except Exception as e:
                raise HTTPException(detail={e},status_code=404)
            return {
                'msg':f"{filename} deleted sucessfullyy.."}
    else:
            return{
                "msg":"No file Found"
            }