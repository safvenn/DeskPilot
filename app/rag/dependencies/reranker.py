class Reranker:

    def __init__(self):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(
            "cross-encoder/ms-marco-MiniLM-L6-v2",
            device="cpu"
        )

    def rerank(self, query, documents, top_k=5):

        if not documents:
            return []

        pairs = [
            (query, doc.payload["page_content"])
            for doc in documents
        ]

        scores = self.model.predict(pairs)

        ranked_documents = []

        for doc, score in zip(documents, scores):
            score += 1

            ranked_documents.append({
                "id": doc.id,
                "score": score,
                "payload": doc.payload,
                "retrieval_score": doc.score,
                "rerank_score": float(score)
            })

        ranked_documents.sort(
            key=lambda x: x["rerank_score"],
            reverse=True
        )

        return ranked_documents[:top_k]
