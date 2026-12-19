# Document Loader: Reads and parses uploaded PDF and CSV files into LangChain document objects.
from pathlib import Path

from langchain_community.document_loaders import PyMuPDFLoader ,CSVLoader
import uuid
from typing import Any, List
import numpy as np
import os

from fastapi import HTTPException
from pathlib import Path




import os
import uuid
import numpy as np

from typing import Any, List
from dotenv import load_dotenv
from fastapi import HTTPException
from qdrant_client import QdrantClient, models




from langchain_text_splitters import RecursiveCharacterTextSplitter
## To load files

# .docx → Docx2txtLoader
# .pdf → PyPDFLoader
# .txt → TextLoader
# .csv → CSVLoader
# .xlsx → UnstructuredExcelLoader or Pandas

##File Injection
def ingestion(pdf_file):
    """Load PDF pages with metadata."""

    pdf_file = Path(pdf_file)

    try:
        loader = PyMuPDFLoader(str(pdf_file))
        documents = loader.load()

        for doc in documents:
            doc.metadata["source"] = pdf_file.name
            doc.metadata["file_type"] = "pdf"

        print(f"Successfully loaded {len(documents)} pages")

        return documents

    except Exception as e:
        raise RuntimeError(f"PDF loading failed: {e}") from e







def split_documents(documents):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=100,
        add_start_index=True
    )

    chunks = splitter.split_documents(documents)

    print("Total chunks:", len(chunks))

    print(chunks[0].page_content)
    print(chunks[0].metadata)

    return chunks






load_dotenv()

DENSE_MODEL = "sentence-transformers/all-minilm-l6-v2"
SPARSE_MODEL = "qdrant/bm25"


class Vector_Store:

    def __init__(
        self,
        collection_name: str = "documents_hybrid"
    ):
        self.collection_name = collection_name
        self.client = None

        self._initialise_store()


    def _initialise_store(self):

        try:
            self.client = QdrantClient(
                url=os.environ["QDRANT_URL"],
                api_key=os.environ["QDRANT_API_KEY"],
                cloud_inference=True,
                timeout=60
            )

            if not self.client.collection_exists(
                self.collection_name
            ):

                self.client.create_collection(
                    collection_name=self.collection_name,

                    vectors_config={
                        "dense": models.VectorParams(
                            size=384,
                            distance=models.Distance.COSINE
                        )
                    },

                    sparse_vectors_config={
                        "sparse": models.SparseVectorParams(
                            modifier=models.Modifier.IDF
                        )
                    }
                )

            # Index filename for filtering and deletion
            info = self.client.get_collection(
                self.collection_name
            )

            if "source" not in (info.payload_schema or {}):
                self.client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name="source",
                    field_schema=models.PayloadSchemaType.KEYWORD,
                    wait=True
                )

            print("Connected to Qdrant Cloud")

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail="Qdrant initialization failed"
            ) from e


    def add_document(
        self,
        docx: List[Any],
        filename: str
    ):

        document = split_documents(docx)

        points = []

        for i, doc in enumerate(document):

            if not doc.page_content.strip():
                continue

            metadata = dict(doc.metadata)

            metadata["doc_index"] = i
            metadata["source"] = filename
            metadata["content_length"] = len(doc.page_content)
            metadata["page_content"] = doc.page_content

            point = models.PointStruct(

                id=str(uuid.uuid4()),

                vector={

                    "dense": models.Document(
                        text=doc.page_content,
                        model=DENSE_MODEL
                    ),

                    "sparse": models.Document(
                        text=doc.page_content,
                        model=SPARSE_MODEL
                    )
                },

                payload=metadata
            )

            points.append(point)

        if not points:
            return

        try:

            # Upload in batches of 32
            for start in range(0, len(points), 32):
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=points[start:start + 32],
                    wait=True
                )

            print(f"Successfully added {len(points)} chunks")

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail="Document insertion failed"
            ) from e


    def delete(self, filename: str):

        try:
            self.client.delete(
                collection_name=self.collection_name,

                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="source",
                                match=models.MatchValue(
                                    value=filename
                                )
                            )
                        ]
                    )
                ),
                wait=True
            )

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail="Document deletion failed"
            ) from e


    def search(self, query: str, top_k: int = 10):

        if not query.strip() or top_k < 1:
            raise HTTPException(
                status_code=400,
                detail="Enter a query and a positive top_k"
            )

        prefetch_limit = max(20, top_k)

        try:

            results = self.client.query_points(
                collection_name=self.collection_name,

                prefetch=[

                    # Dense search
                    models.Prefetch(
                        query=models.Document(
                            text=query,
                            model=DENSE_MODEL
                        ),
                        using="dense",
                        limit=prefetch_limit
                    ),

                    # Sparse search
                    models.Prefetch(
                        query=models.Document(
                            text=query,
                            model=SPARSE_MODEL
                        ),
                        using="sparse",
                        limit=prefetch_limit
                    )
                ],

                # Combine both results
                query=models.FusionQuery(
                    fusion=models.Fusion.RRF
                ),

                limit=top_k,
                with_payload=True
            )

            return results.points

        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail="Hybrid search failed"
            ) from e



