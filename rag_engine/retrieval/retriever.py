import logging
from dataclasses import dataclass
from typing import Any

from rag_engine.config.settings import get_settings

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    id: str
    content: str
    score: float
    metadata: dict[str, Any]


class RAGRetriever:
    """RAG Retriever with multi-vector search capabilities."""

    def __init__(self) -> None:
        settings = get_settings()
        self.top_k = settings.RETRIEVAL_TOP_K
        self.embedding_model = settings.EMBEDDING_MODEL
        self._embedder = None
        self._initialized = False

    async def retrieve(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        """Retrieve relevant chunks for a query."""
        k = top_k or self.top_k
        
        if not self._initialized:
            await self._init()
        
        query_embedding = await self._encode(query)

        if not query_embedding:
            return []

        results = await self._search(query_embedding, k)
        
        return [
            {
                "id": r.id,
                "content": r.content,
                "score": r.score,
                "metadata": r.metadata,
            }
            for r in results
        ]

    async def _init(self) -> None:
        """Initialize embedder and vector store."""
        try:
            import httpx
            
            settings = get_settings()
            resp = await httpx.AsyncClient().get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            if resp.status_code == 200:
                logger.info("Ollama available for embeddings")
            
            self._initialized = True
        except Exception as e:
            logger.warning(f"Embedder initialization: {e}")
            self._initialized = True

    async def _encode(self, text: str) -> list[float]:
        """Encode text to embedding vector."""
        try:
            import httpx
            settings = get_settings()
            
            resp = await httpx.AsyncClient(timeout=30.0).post(
                f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                json={"model": self.embedding_model, "prompt": text},
            )
            if resp.status_code == 200:
                return resp.json().get("embedding", [])
        except Exception as e:
            logger.warning(f"Embedding encoding failed: {e}")
        
        return self._fallback_encode(text)

    def _fallback_encode(self, text: str) -> list[float]:
        """Fallback lexical encoding - returns empty list to let caller handle no results."""
        return []

    async def _search(self, query_embedding: list[float], top_k: int) -> list[RetrievedChunk]:
        """Search vector store for similar chunks."""
        from rag_engine.kb.vector_store.qdrant_client import QdrantStore

        store = QdrantStore()
        qdrant_results = store.search(query_vector=query_embedding, limit=top_k)

        results = []
        for r in qdrant_results:
            results.append(RetrievedChunk(
                id=r.payload.get("doc_id", ""),
                content=r.payload.get("text", ""),
                score=r.score,
                metadata=r.payload,
            ))

        return results


_retriever_instance: RAGRetriever | None = None


def get_retriever() -> RAGRetriever:
    global _retriever_instance
    if _retriever_instance is None:
        _retriever_instance = RAGRetriever()
    return _retriever_instance