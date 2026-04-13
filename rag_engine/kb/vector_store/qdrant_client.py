"""Clean Qdrant client wrapper with knowledge graph integration."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from hashlib import md5
from typing import Any, Protocol

import numpy as np
from qdrant_client import QdrantClient, models

logger = logging.getLogger(__name__)


@dataclass
class QdrantConfig:
    url: str = ""
    collection: str = "codebase_chunks"
    timeout_sec: int = 4
    vector_size: int = 0
    distance: models.Distance = models.Distance.COSINE
    enable: bool = False

    @classmethod
    def from_env(cls) -> QdrantConfig:
        enable = os.getenv("RETRIEVER_ENABLE_QDRANT", "false").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        return cls(
            url=os.getenv("RETRIEVER_QDRANT_URL", "").strip(),
            collection=os.getenv("RETRIEVER_QDRANT_COLLECTION", "codebase_chunks").strip()
            or "codebase_chunks",
            timeout_sec=int(os.getenv("RETRIEVER_QDRANT_TIMEOUT_SEC", "4")),
            enable=enable,
        )


@dataclass
class VectorPoint:
    id: int
    vector: list[float]
    payload: dict[str, Any]


@dataclass
class SearchResult:
    doc_id: str
    score: float
    payload: dict[str, Any]


class EmbedderProtocol(Protocol):
    def encode(self, texts: list[str], normalize_embeddings: bool = True) -> Any: ...


class KnowledgeGraphProtocol(Protocol):
    def neighbors(self, doc_id: str, max_hops: int = 2) -> list[str]: ...


class QdrantStore:
    def __init__(self, config: QdrantConfig | None = None) -> None:
        self.config = config or QdrantConfig.from_env()
        self._client: QdrantClient | None = None
        self._collection_ready: bool = False
        self._sync_fingerprint: str = ""

    @property
    def is_ready(self) -> bool:
        return self.config.enable and self._client is not None and self._collection_ready

    def connect(self) -> bool:
        if not self.config.enable:
            logger.debug("QdrantStore: disabled via config")
            return False
        if not self.config.url:
            logger.warning("QdrantStore: no URL configured")
            return False

        try:
            self._client = QdrantClient(
                url=self.config.url, timeout=self.config.timeout_sec
            )
            logger.info(f"QdrantStore: connected to {self.config.url}")
            return True
        except Exception as e:
            logger.error(f"QdrantStore: connection failed: {e}")
            self._client = None
            return False

    def ensure_collection(self, vector_size: int) -> bool:
        if not self._client or vector_size <= 0:
            return False

        try:
            exists = self._client.collection_exists(self.config.collection)
        except Exception:
            exists = False

        if not exists:
            try:
                self._client.create_collection(
                    collection_name=self.config.collection,
                    vectors_config=models.VectorParams(
                        size=vector_size, distance=self.config.distance
                    ),
                )
                logger.info(
                    f"QdrantStore: created collection '{self.config.collection}' "
                    f"with vector_size={vector_size}, distance={self.config.distance.name}"
                )
            except Exception as e:
                logger.error(f"QdrantStore: failed to create collection: {e}")
                return False

        self._collection_ready = True
        return True

    def upsert_batch(
        self, points: list[VectorPoint], wait: bool = False
    ) -> bool:
        if not self.is_ready:
            return False

        try:
            self._client.upsert(
                collection_name=self.config.collection,
                points=[
                    models.PointStruct(
                        id=p.id,
                        vector=p.vector,
                        payload=p.payload,
                    )
                    for p in points
                ],
                wait=wait,
            )
            return True
        except Exception as e:
            logger.error(f"QdrantStore: upsert failed: {e}")
            return False

    def search(
        self,
        query_vector: list[float],
        limit: int = 10,
        with_payload: bool = True,
        score_threshold: float | None = None,
    ) -> list[SearchResult]:
        if not self.is_ready:
            return []

        try:
            results = self._client.search(
                collection_name=self.config.collection,
                query_vector=query_vector,
                limit=limit,
                with_payload=with_payload,
                score_threshold=score_threshold,
            )
            return [
                SearchResult(
                    doc_id=(r.payload or {}).get("doc_id", ""),
                    score=r.score,
                    payload=r.payload or {},
                )
                for r in results
            ]
        except Exception as e:
            logger.error(f"QdrantStore: search failed: {e}")
            return []

    def delete_by_doc_id(self, doc_ids: list[str], wait: bool = True) -> bool:
        if not self.is_ready or not doc_ids:
            return False

        try:
            for doc_id in doc_ids:
                self._client.delete(
                    collection_name=self.config.collection,
                    points_selector=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="doc_id",
                                match=models.MatchValue(value=doc_id),
                            )
                        ]
                    ),
                    wait=wait,
                )
            return True
        except Exception as e:
            logger.error(f"QdrantStore: delete failed: {e}")
            return False

    def get_point_count(self) -> int:
        if not self.is_ready:
            return 0

        try:
            info = self._client.get_collection(self.config.collection)
            return info.vectors_count
        except Exception:
            return 0

    @staticmethod
    def stable_point_id(doc_id: str) -> int:
        return int(md5(doc_id.encode("utf-8")).hexdigest()[:16], 16)


class KnowledgeGraphStore:
    """NetworkX-based knowledge graph for semantic traversal."""

    def __init__(self) -> None:
        self._graph: Any = None
        self._nx: Any = None
        self._initialized: bool = False

    def build_from_docs(self, docs: list[dict[str, Any]]) -> None:
        try:
            import networkx as nx
        except Exception:
            logger.warning("KnowledgeGraphStore: networkx not available")
            return

        self._nx = nx
        self._graph = nx.Graph()

        stem_index: dict[str, set[str]] = {}
        basename_index: dict[str, set[str]] = {}
        file_chunks: dict[str, list[tuple[int, str]]] = {}

        for doc in docs:
            doc_id = str(doc["id"])
            doc_name = str(doc.get("name", ""))
            stem = str(doc.get("stem", "")).lower()

            self._graph.add_node(doc_id, name=doc_name)
            if stem:
                stem_index.setdefault(stem, set()).add(doc_id)

            basename = doc_name.split("#", 1)[0]
            if basename:
                basename_index.setdefault(basename.lower(), set()).add(doc_id)

            if doc_id.startswith("file:"):
                parts = doc_id.split(":")
                if len(parts) >= 3:
                    rel_name = parts[1]
                    try:
                        line_no = int(parts[2])
                    except Exception:
                        line_no = 1
                    file_chunks.setdefault(rel_name, []).append(
                        (line_no, doc_id)
                    )

        for chunks in file_chunks.values():
            chunks.sort(key=lambda x: x[0])
            for idx in range(len(chunks) - 1):
                self._graph.add_edge(
                    chunks[idx][1],
                    chunks[idx + 1][1],
                    relation="next_chunk",
                )

        for ids in stem_index.values():
            id_list = list(ids)
            for idx in range(len(id_list) - 1):
                self._graph.add_edge(
                    id_list[idx], id_list[idx + 1], relation="same_stem"
                )

        token_index: dict[str, set[str]] = {}
        import re

        TOKEN_RE = re.compile(r"[a-zA-Zа-яА-Я0-9_]+")
        for token, ids in stem_index.items():
            if len(token) >= 3:
                token_index[token] = ids

        for doc in docs:
            doc_id = str(doc["id"])
            text = str(doc.get("text", ""))
            for tok in TOKEN_RE.findall(text):
                if len(tok) >= 3:
                    linked_ids = token_index.get(tok)
                    if linked_ids:
                        for lid in linked_ids:
                            if lid != doc_id:
                                self._graph.add_edge(
                                    doc_id, lid, relation="token"
                                )

        self._initialized = True
        logger.info(
            f"KnowledgeGraphStore: built graph with {self._graph.number_of_nodes()} nodes, "
            f"{self._graph.number_of_edges()} edges"
        )

    def neighbors(self, doc_id: str, max_hops: int = 2) -> list[str]:
        if not self._initialized or not self._graph or doc_id not in self._graph:
            return []

        try:
            paths = self._nx.single_source_shortest_path_length(
                self._graph, doc_id, cutoff=max_hops
            )
            return [
                node
                for node, dist in paths.items()
                if node != doc_id and dist > 0
            ]
        except Exception:
            return []

    def score_boost(
        self,
        seed_doc_ids: list[str],
        all_doc_ids: list[str],
        base_scores: dict[str, float],
        max_hops: int = 2,
        weight: float = 0.15,
    ) -> dict[str, float]:
        if not self._initialized or not self._graph:
            return base_scores

        raw_scores: dict[str, float] = {did: 0.0 for did in all_doc_ids}

        for seed_id in seed_doc_ids:
            seed_score = base_scores.get(seed_id, 0.0)
            if seed_score <= 0:
                continue
            try:
                paths = self._nx.single_source_shortest_path_length(
                    self._graph, seed_id, cutoff=max_hops
                )
            except Exception:
                continue

            for node_id, dist in paths.items():
                if node_id not in raw_scores:
                    continue
                raw_scores[node_id] += seed_score / (1.0 + float(dist))

        max_graph = max(raw_scores.values()) if raw_scores else 0.0

        out = {}
        for doc_id in all_doc_ids:
            graph_score = (
                raw_scores.get(doc_id, 0.0) / max_graph if max_graph > 0 else 0.0
            )
            base = base_scores.get(doc_id, 0.0)
            out[doc_id] = (1.0 - weight) * base + weight * graph_score

        return out

    @property
    def is_initialized(self) -> bool:
        return self._initialized


class HybridRetriever:
    """Hybrid retriever combining Qdrant vector search with knowledge graph."""

    def __init__(
        self,
        store: QdrantStore | None = None,
        graph: KnowledgeGraphStore | None = None,
    ) -> None:
        self.store = store or QdrantStore()
        self.graph = graph or KnowledgeGraphStore()

    def initialize(self, embedder: EmbedderProtocol) -> bool:
        if not self.store.connect():
            return False
        self._embedder = embedder
        return True

    def sync_documents(
        self, docs: list[dict[str, Any]], embedder: EmbedderProtocol
    ) -> bool:
        if not self.store.is_ready:
            return False

        texts = [d["text"] for d in docs]
        try:
            vectors = embedder.encode(texts, normalize_embeddings=True)
        except Exception as e:
            logger.error(f"HybridRetriever: embedding failed: {e}")
            return False

        if not vectors or len(vectors) == 0:
            return False

        vector_size = len(vectors[0])
        if not self.store.ensure_collection(vector_size):
            return False

        points = []
        for idx, doc in enumerate(docs):
            vec = [float(v) for v in vectors[idx]]
            point_id = QdrantStore.stable_point_id(str(doc["id"]))
            points.append(
                VectorPoint(
                    id=point_id,
                    vector=vec,
                    payload={
                        "doc_id": doc["id"],
                        "name": doc.get("name", ""),
                        "stem": doc.get("stem", ""),
                    },
                )
            )

        return self.store.upsert_batch(points)

    def search(
        self,
        query: str,
        embedder: EmbedderProtocol,
        limit: int = 10,
        use_graph_boost: bool = True,
        graph_weight: float = 0.15,
    ) -> list[dict[str, Any]]:
        if not self.store.is_ready:
            return []

        try:
            query_vec = embedder.encode([query], normalize_embeddings=True)[0]
        except Exception as e:
            logger.error(f"HybridRetriever: query encoding failed: {e}")
            return []

        qdrant_results = self.store.search(
            query_vector=[float(v) for v in query_vec],
            limit=limit * 3,
        )

        if not qdrant_results:
            return []

        base_scores: dict[str, float] = {r.doc_id: r.score for r in qdrant_results}
        all_doc_ids = list(base_scores.keys())

        if use_graph_boost and self.graph.is_initialized:
            seeds = sorted(
                all_doc_ids, key=lambda d: base_scores.get(d, 0.0), reverse=True
            )[:5]
            base_scores = self.graph.score_boost(
                seed_doc_ids=seeds,
                all_doc_ids=all_doc_ids,
                base_scores=base_scores,
                weight=graph_weight,
            )

        results = []
        for r in qdrant_results:
            results.append(
                {
                    "doc_id": r.doc_id,
                    "name": r.payload.get("name", ""),
                    "score": base_scores.get(r.doc_id, r.score),
                    "vector_score": r.score,
                }
            )

        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:limit]