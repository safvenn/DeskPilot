from app.rag.dependencies.injection import Vector_Store
from app.rag.dependencies.reranker import Reranker


class RAGRetriver:
    """Run Qdrant hybrid search followed by optional neural reranking."""

    def __init__(self, vectorstore: Vector_Store, reranker: Reranker | None = None):
        self.vectorstore = vectorstore
        self.reranker = reranker

    def retrive(
        self,
        query: str,
        initial_top_k: int = 30,
        final_top_k: int = 5,
        threshold: float | None = None,
    ):
        candidates = self.vectorstore.search(query, top_k=initial_top_k)
        if self.reranker is not None:
            print(f"Reranking {len(candidates)} candidates with threshold {threshold}...")
            return self.reranker.rerank(query, candidates, top_k=final_top_k)
        # Keep the same payload interface for tools even without a cross-encoder.
        return [
            {"id": point.id, "payload": point.payload, "score": point.score, "retrieval_score": point.score}
            for point in candidates[:final_top_k]
        ]
