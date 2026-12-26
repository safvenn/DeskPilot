import csv
from io import StringIO
from pathlib import PurePath

from langchain_community.document_loaders.parsers.pdf import PyMuPDFParser
from langchain_core.documents.base import Blob, Document


def load_document(filename: str, content: bytes) -> list[Document]:
    """Parse an upload without creating an application-managed file."""
    extension = PurePath(filename).suffix.lower()
    if extension == ".pdf":
        blob = Blob.from_data(content, path=filename)
        documents = PyMuPDFParser().parse(blob)
    elif extension == ".csv":
        rows = csv.DictReader(StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
        documents = []
        for index, row in enumerate(rows):
            if None in row:
                raise ValueError("Unexpected CSV columns")
            if any(value and value.strip() for value in row.values()):
                documents.append(Document(
                    page_content="\n".join(f"{key.strip()}: {(value or '').strip()}" for key, value in row.items()),
                    metadata={"row": index},
                ))
    else:
        raise ValueError("Unsupported document type")
    if not any(doc.page_content.strip() for doc in documents):
        raise ValueError("No readable text")
    for doc in documents:
        doc.metadata.update(source=filename, source_file=filename, file_type=extension[1:])
    return documents



