from hashlib import md5
from pathlib import Path
import importlib
import json
import logging
import math
import os
import re
import time
from typing import Any

logger = logging.getLogger(__name__)

class Retriever:
    _TOKEN_RE = re.compile(r"[a-zA-Zа-яА-Я0-9_]+")

    def __init__(self) -> None:
        self.project_root = Path(__file__).resolve().parents[2]
        self.config_errors: list[str] = []

        templates_dir = self._read_env_str("RETRIEVER_TEMPLATES_DIR")
        self.templates_dir = self._resolve_path(templates_dir, self.project_root, self.project_root / "kb" / "templates")

        index_root = self._read_env_str("RETRIEVER_INDEX_ROOT")
        if not index_root:
            self.config_errors.append("retriever_config: missing required env RETRIEVER_INDEX_ROOT")
            self.index_root = self.project_root
        else:
            self.index_root = self._resolve_path(index_root, self.project_root, self.project_root)

        synonyms_path = self._read_env_str("RETRIEVER_SYNONYMS_PATH")
        ignore_dirs_path = self._read_env_str("RETRIEVER_IGNORE_DIRS_PATH")
        self.synonyms = self._load_synonyms(self._resolve_path(synonyms_path, self.project_root, self.project_root / "kb" / "retriever" / "synonyms.json"))
        self.ignore_dirs = self._load_ignore_dirs(self._resolve_path(ignore_dirs_path, self.project_root, self.project_root / "kb" / "retriever" / "ignore_dirs.txt"))

        ext_list = self._read_env_str("RETRIEVER_INDEX_EXTENSIONS")
        if not ext_list:
            ext_list = ".lua,.py,.md,.txt,.yml,.yaml"
        self.index_extensions = {
            ext.strip().lower() if ext.strip().startswith(".") else f".{ext.strip().lower()}"
            for ext in ext_list.split(",")
            if ext.strip()
        }

        self.chunk_lines = max(20, self._read_env_int("RETRIEVER_INDEX_CHUNK_LINES", 80))
        self.chunk_overlap = max(0, self._read_env_int("RETRIEVER_INDEX_CHUNK_OVERLAP_LINES", 16))
        if self.chunk_overlap >= self.chunk_lines:
            self.chunk_overlap = max(0, self.chunk_lines // 4)

        self.cpu_only = self._env_bool("RETRIEVER_CPU_ONLY", True)
        self.use_spacy = self._env_bool("RETRIEVER_USE_SPACY", True)
        self.use_embeddings = self._env_bool("RETRIEVER_USE_EMBEDDINGS", False)
        self.use_reranker = self._env_bool("RETRIEVER_USE_RERANKER", False)
        self.enable_code_graph = self._env_bool("RETRIEVER_ENABLE_CODE_GRAPH", True)
        self.graph_weight = self._read_env_float_optional("RETRIEVER_GRAPH_WEIGHT", 0.15)
        self.graph_max_hops = self._read_env_int_optional("RETRIEVER_GRAPH_MAX_HOPS", 2)

        self.enable_qdrant = self._env_bool("RETRIEVER_ENABLE_QDRANT", False)
        self.qdrant_url = self._read_env_str("RETRIEVER_QDRANT_URL")
        self.qdrant_collection = self._read_env_str("RETRIEVER_QDRANT_COLLECTION")
        self.qdrant_timeout_sec = self._read_env_int("RETRIEVER_QDRANT_TIMEOUT_SEC", 4)
        if self.enable_qdrant and (not self.qdrant_url or not self.qdrant_collection):
            self.config_errors.append(
                "retriever_config: RETRIEVER_ENABLE_QDRANT=true requires RETRIEVER_QDRANT_URL and RETRIEVER_QDRANT_COLLECTION"
            )
            self.enable_qdrant = False

        self.spacy_model = self._read_env_str("RETRIEVER_SPACY_MODEL")
        spacy_fallback_raw = self._read_env_str("RETRIEVER_SPACY_FALLBACK_MODELS")
        self.spacy_fallback_models = [item.strip() for item in spacy_fallback_raw.split(",") if item.strip()]
        self.embedding_model = self._read_env_str("RETRIEVER_EMBEDDING_MODEL")
        self.embedding_backend = self._read_env_str("RETRIEVER_EMBEDDING_BACKEND") or "openvino"
        self.use_quantized = self._env_bool("RETRIEVER_EMBEDDING_USE_QUANTIZED", True)
        self.reranker_model = self._read_env_str("RETRIEVER_RERANKER_MODEL")

        if self.use_embeddings and not self.embedding_model:
            self.config_errors.append(
                "retriever_config: RETRIEVER_USE_EMBEDDINGS=true requires RETRIEVER_EMBEDDING_MODEL"
            )
            self.use_embeddings = False

        if self.use_reranker and not self.reranker_model:
            self.config_errors.append(
                "retriever_config: RETRIEVER_USE_RERANKER=true requires RETRIEVER_RERANKER_MODEL"
            )
            self.use_reranker = False

        self.lexical_weight = self._read_env_float("RETRIEVER_LEXICAL_WEIGHT", 0.35)
        self.embedding_weight = self._read_env_float("RETRIEVER_EMBEDDING_WEIGHT", 0.65)
        self.reranker_weight = self._read_env_float("RETRIEVER_RERANKER_WEIGHT", 0.8)
        self.preselect_candidates = max(4, self._read_env_int("RETRIEVER_PRESELECT_CANDIDATES", 8))
        self.stem_match_score = self._read_env_float("RETRIEVER_STEM_MATCH_SCORE", 2.5)
        self.token_match_score = self._read_env_float("RETRIEVER_TOKEN_MATCH_SCORE", 1.25)
        self.blob_match_score = self._read_env_float("RETRIEVER_BLOB_MATCH_SCORE", 0.5)
        self.length_norm_divisor = self._read_env_float("RETRIEVER_LENGTH_NORM_DIVISOR", 200.0)

        self._nlp: Any = None
        self._spacy_failed = False
        self._embedder: Any = None
        self._embedder_failed = False
        self._reranker: Any = None
        self._reranker_failed = False

        self._qdrant_client: Any = None
        self._qdrant_failed = False
        self._qdrant_collection_ready = False
        self._qdrant_sync_fingerprint = ""

        self._networkx: Any = None
        self._networkx_failed = False
        self._code_graph: Any = None
        self._code_graph_cache_key = ""

        self._doc_embedding_cache: dict[str, list[float]] = {}
        self._docs_cache: list[dict[str, Any]] = []
        self._docs_cache_key = ""
        self._docs_cache_at = 0.0
        self._docs_cache_ttl_sec = max(0, self._read_env_int("RETRIEVER_DOCS_CACHE_TTL_SEC", 300))

    def top_k(self, prompt: str, k: int = 3) -> list[str]:
        scored = self.top_k_with_scores(prompt, k)
        return [item["text"] for item in scored]

    def top_k_with_scores(self, prompt: str, k: int = 3) -> list[dict]:
        docs = self._load_docs()
        if not docs:
            return []

        terms = self._expand_terms(self._tokenize(prompt))
        scored_docs: list[dict[str, Any]] = []
        for doc in docs:
            scored_docs.append(
                {
                    "id": doc["id"],
                    "name": doc["name"],
                    "text": doc["text"],
                    "lexical": self._score_doc(doc["stem"], doc["text"], terms),
                    "embedding": 0.0,
                    "graph": 0.0,
                    "rerank": 0.0,
                    "score": 0.0,
                }
            )

        self._apply_embedding_scores(prompt, scored_docs)
        self._apply_combined_scores(scored_docs)
        self._apply_graph_scores(scored_docs)

        scored_docs.sort(key=lambda item: item["score"], reverse=True)
        candidate_count = min(len(scored_docs), max(k, self.preselect_candidates))
        candidates = scored_docs[:candidate_count]

        self._apply_rerank_scores(prompt, candidates)
        for item in candidates:
            item["score"] = self._blend_with_reranker(item["score"], item["rerank"])

        candidates.sort(key=lambda item: item["score"], reverse=True)
        ranked = [
            {"name": item["name"], "score": round(float(item["score"]), 3), "text": item["text"]}
            for item in candidates[: max(1, k)]
            if float(item["score"]) > 0
        ]
        if ranked:
            return ranked

        all_docs = candidates + scored_docs
        if not all_docs:
            logger.warning("No documents found in retrieval")
            return []

        top = all_docs[0]
        return [{"name": top["name"], "score": round(float(top["score"]), 3), "text": top["text"]}]

    def _load_docs(self) -> list[dict[str, Any]]:
        cache_key = "|".join(
            [
                str(self.templates_dir) if self.templates_dir is not None else "",
                str(self.index_root),
                ",".join(sorted(self.index_extensions)),
                str(self.chunk_lines),
                str(self.chunk_overlap),
            ]
        )

        if (
            self._docs_cache
            and self._docs_cache_key == cache_key
            and self._docs_cache_ttl_sec > 0
            and (time.time() - self._docs_cache_at) <= self._docs_cache_ttl_sec
        ):
            return self._docs_cache

        docs: list[dict[str, Any]] = []
        docs.extend(self._load_template_docs())
        docs.extend(self._load_file_first_docs())

        self._build_code_graph(docs, cache_key)

        self._docs_cache = docs
        self._docs_cache_key = cache_key
        self._docs_cache_at = time.time()
        return docs

    def _build_code_graph(self, docs: list[dict[str, Any]], cache_key: str) -> None:
        if not self.enable_code_graph:
            self._code_graph = None
            self._code_graph_cache_key = ""
            return

        if self._code_graph is not None and self._code_graph_cache_key == cache_key:
            return

        networkx = self._get_networkx()
        if networkx is None:
            self._code_graph = None
            self._code_graph_cache_key = ""
            return

        graph = networkx.Graph()
        stem_index: dict[str, set[str]] = {}
        basename_index: dict[str, set[str]] = {}
        file_chunks: dict[str, list[tuple[int, str]]] = {}

        for doc in docs:
            doc_id = str(doc["id"])
            doc_name = str(doc["name"])
            stem = str(doc["stem"]).lower()
            graph.add_node(doc_id)

            if stem:
                stem_index.setdefault(stem, set()).add(doc_id)

            basename = Path(doc_name.split("#", 1)[0]).name.lower()
            if basename:
                basename_index.setdefault(basename, set()).add(doc_id)

            if doc_id.startswith("file:"):
                parts = doc_id.split(":")
                if len(parts) >= 3:
                    rel_name = parts[1]
                    try:
                        line_no = int(parts[2])
                    except Exception:
                        line_no = 1
                    file_chunks.setdefault(rel_name, []).append((line_no, doc_id))

        for chunks in file_chunks.values():
            chunks.sort(key=lambda item: item[0])
            for idx in range(len(chunks) - 1):
                graph.add_edge(chunks[idx][1], chunks[idx + 1][1])

        for ids in stem_index.values():
            if len(ids) < 2:
                continue
            id_list = list(ids)
            for idx in range(len(id_list) - 1):
                graph.add_edge(id_list[idx], id_list[idx + 1])

        token_index: dict[str, set[str]] = {}
        for token, ids in stem_index.items():
            if len(token) >= 3:
                token_index[token] = ids
        for token, ids in basename_index.items():
            for tok in self._tokenize(token.replace(".", " ").replace("_", " ")):
                if len(tok) >= 3:
                    token_index.setdefault(tok, set()).update(ids)

        for doc in docs:
            doc_id = str(doc["id"])
            doc_tokens = self._tokenize(str(doc["text"]))
            for tok in doc_tokens:
                linked_ids = token_index.get(tok)
                if not linked_ids:
                    continue
                for linked_id in linked_ids:
                    if linked_id != doc_id:
                        graph.add_edge(doc_id, linked_id)

        self._code_graph = graph
        self._code_graph_cache_key = cache_key

    def _load_template_docs(self) -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = []
        if self.templates_dir is None or not self.templates_dir.exists():
            return docs

        for file in self.templates_dir.glob("*.lua"):
            text = file.read_text(encoding="utf-8")
            docs.append({"id": f"template:{file.name}", "name": file.name, "stem": file.stem, "text": text})
        return docs

    def _load_file_first_docs(self) -> list[dict[str, Any]]:
        docs: list[dict[str, Any]] = []
        if not self.index_root.exists():
            return docs

        for file_path in self.index_root.rglob("*"):
            if not file_path.is_file() or file_path.suffix.lower() not in self.index_extensions:
                continue
            if self._is_ignored_path(file_path):
                continue

            try:
                raw = file_path.read_text(encoding="utf-8")
            except Exception:
                continue

            lines = raw.splitlines()
            if not lines:
                continue

            rel_name = str(file_path.relative_to(self.index_root)).replace("\\", "/")
            if len(lines) <= self.chunk_lines:
                docs.append({"id": f"file:{rel_name}:1", "name": rel_name, "stem": file_path.stem, "text": raw})
                continue

            step = max(1, self.chunk_overlap)
            for start in range(0, len(lines), step):
                end = min(len(lines), start + self.chunk_lines)
                chunk = "\n".join(lines[start:end]).strip()
                if not chunk:
                    continue
                docs.append(
                    {
                        "id": f"file:{rel_name}:{start + 1}",
                        "name": f"{rel_name}#L{start + 1}",
                        "stem": file_path.stem,
                        "text": chunk,
                    }
                )
                if end >= len(lines):
                    break

        return docs

    def get_runtime_config_errors(self) -> list[str]:
        return list(self.config_errors)

    def _is_ignored_path(self, path: Path) -> bool:
        return any(part in self.ignore_dirs for part in path.parts)

    @staticmethod
    def _resolve_path(value: str, base_dir: Path, fallback: Path) -> Path:
        if not value:
            return fallback.resolve()
        candidate = Path(value)
        return candidate.resolve() if candidate.is_absolute() else (base_dir / candidate).resolve()

    def _load_synonyms(self, path: Path) -> dict[str, set[str]]:
        if not path.exists():
            return {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return {}

        normalized: dict[str, set[str]] = {}
        if not isinstance(raw, dict):
            return normalized

        for key, values in raw.items():
            k = str(key).strip().lower()
            if not k:
                continue
            if isinstance(values, list):
                normalized[k] = {str(v).strip().lower() for v in values if str(v).strip()}
            elif isinstance(values, str) and values.strip():
                normalized[k] = {values.strip().lower()}
        return normalized

    def _load_ignore_dirs(self, path: Path) -> set[str]:
        if not path.exists():
            return set()
        out: set[str] = set()
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                item = line.strip()
                if not item or item.startswith("#"):
                    continue
                out.add(item)
        except Exception:
            return set()
        return out

    def _apply_embedding_scores(self, prompt: str, scored_docs: list[dict[str, Any]]) -> None:
        if not scored_docs or not self.use_embeddings:
            return

        embedder = self._get_embedder()
        if embedder is None:
            return

        dense_scores = self._query_dense_scores_qdrant(prompt, embedder, scored_docs)
        if dense_scores:
            for item in scored_docs:
                item["embedding"] = float(dense_scores.get(item["id"], 0.0))
            return

        query_vec = self._encode_text(embedder, prompt)
        if not query_vec:
            return

        for item in scored_docs:
            cache_key = item["id"]
            doc_vec = self._doc_embedding_cache.get(cache_key)
            if doc_vec is None:
                doc_vec = self._encode_text(embedder, item["text"])
                if doc_vec:
                    self._doc_embedding_cache[cache_key] = doc_vec
            item["embedding"] = self._cosine_similarity(query_vec, doc_vec)

    def _query_dense_scores_qdrant(self, prompt: str, embedder: Any, scored_docs: list[dict[str, Any]]) -> dict[str, float]:
        client = self._get_qdrant_client()
        if client is None:
            return {}

        query_vec = self._encode_text(embedder, prompt)
        if not query_vec:
            return {}

        self._sync_docs_to_qdrant(client, embedder, scored_docs)

        try:
            result = client.query_points(
                collection_name=self.qdrant_collection,
                query=query_vec,
                limit=min(len(scored_docs), max(25, self.preselect_candidates * 4)),
                with_payload=True,
            )
        except Exception:
            self._qdrant_failed = True
            self._qdrant_client = None
            return {}

        points = getattr(result, "points", None) or []
        out: dict[str, float] = {}
        for point in points:
            payload = getattr(point, "payload", {}) or {}
            doc_id = payload.get("doc_id")
            if doc_id:
                out[str(doc_id)] = max(0.0, float(getattr(point, "score", 0.0)))
        return out

    def _sync_docs_to_qdrant(self, client: Any, embedder: Any, scored_docs: list[dict[str, Any]]) -> None:
        fingerprint = self._build_docs_fingerprint(scored_docs)
        if fingerprint == self._qdrant_sync_fingerprint:
            return

        texts = [item["text"] for item in scored_docs]
        try:
            vectors = embedder.encode(texts, normalize_embeddings=True)
        except Exception:
            return

        if vectors is None or len(vectors) == 0:
            return

        vector_size = len(vectors[0])
        if vector_size <= 0:
            return

        if not self._qdrant_collection_ready and not self._ensure_qdrant_collection(client, vector_size):
            return

        try:
            from qdrant_client import models
        except Exception:
            self._qdrant_failed = True
            return

        points: list[Any] = []
        for idx, item in enumerate(scored_docs):
            vec = [float(v) for v in vectors[idx]]
            points.append(
                models.PointStruct(
                    id=self._stable_point_id(item["id"]),
                    vector=vec,
                    payload={"doc_id": item["id"], "name": item["name"]},
                )
            )

        try:
            client.upsert(collection_name=self.qdrant_collection, points=points, wait=False)
            self._qdrant_sync_fingerprint = fingerprint
        except Exception:
            self._qdrant_failed = True
            self._qdrant_client = None

    def _build_docs_fingerprint(self, scored_docs: list[dict[str, Any]]) -> str:
        raw = "|".join(f"{item['id']}:{len(item['text'])}" for item in scored_docs)
        return md5(raw.encode("utf-8")).hexdigest()

    def _stable_point_id(self, doc_id: str) -> int:
        return int(md5(doc_id.encode("utf-8")).hexdigest()[:16], 16)

    def _get_qdrant_client(self) -> Any | None:
        if not self.enable_qdrant or self._qdrant_failed:
            return None
        if self._qdrant_client is not None:
            return self._qdrant_client

        try:
            from qdrant_client import QdrantClient
            self._qdrant_client = QdrantClient(url=self.qdrant_url, timeout=self.qdrant_timeout_sec)
            return self._qdrant_client
        except Exception:
            self._qdrant_failed = True
            self._qdrant_client = None
            return None

    def _ensure_qdrant_collection(self, client: Any, vector_size: int) -> bool:
        try:
            from qdrant_client import models
        except Exception:
            self._qdrant_failed = True
            return False

        try:
            exists = client.collection_exists(self.qdrant_collection)
        except Exception:
            exists = False

        if not exists:
            try:
                client.create_collection(
                    collection_name=self.qdrant_collection,
                    vectors_config=models.VectorParams(size=vector_size, distance=models.Distance.COSINE),
                )
            except Exception:
                self._qdrant_failed = True
                return False

        self._qdrant_collection_ready = True
        return True

    def _apply_combined_scores(self, scored_docs: list[dict[str, Any]]) -> None:
        lexical_vals = [float(item["lexical"]) for item in scored_docs]
        lexical_max = max(lexical_vals) if lexical_vals else 0.0
        for item in scored_docs:
            lexical_norm = (float(item["lexical"]) / lexical_max) if lexical_max > 0 else 0.0
            emb = max(0.0, float(item.get("embedding", 0.0)))
            item["score"] = self.lexical_weight * lexical_norm + self.embedding_weight * emb if self.use_embeddings else lexical_norm

    def _apply_graph_scores(self, scored_docs: list[dict[str, Any]]) -> None:
        if not scored_docs or not self.enable_code_graph or self.graph_weight <= 0:
            return
        if self._code_graph is None:
            return

        graph = self._code_graph
        networkx = self._get_networkx()
        if networkx is None:
            return
        max_hops = max(1, self.graph_max_hops)

        seeds = sorted(scored_docs, key=lambda item: float(item.get("score", 0.0)), reverse=True)[:5]
        if not seeds:
            return

        raw_scores: dict[str, float] = {str(item["id"]): 0.0 for item in scored_docs}
        for seed in seeds:
            seed_id = str(seed["id"])
            seed_score = max(0.0, float(seed.get("score", 0.0)))
            if seed_score <= 0:
                continue
            try:
                path_lengths = networkx.single_source_shortest_path_length(graph, seed_id, cutoff=max_hops)
            except Exception:
                continue
            for node_id, dist in path_lengths.items():
                if node_id not in raw_scores:
                    continue
                raw_scores[node_id] += seed_score / (1.0 + float(dist))

        max_graph = max(raw_scores.values()) if raw_scores else 0.0
        for item in scored_docs:
            doc_id = str(item["id"])
            graph_score = (raw_scores.get(doc_id, 0.0) / max_graph) if max_graph > 0 else 0.0
            item["graph"] = graph_score
            base = float(item.get("score", 0.0))
            item["score"] = (1.0 - self.graph_weight) * base + self.graph_weight * graph_score

    def _apply_rerank_scores(self, prompt: str, candidates: list[dict[str, Any]]) -> None:
        if not candidates or not self.use_reranker:
            return

        reranker = self._get_reranker()
        if reranker is None:
            return

        pairs = [(prompt, item["text"]) for item in candidates]
        try:
            raw_scores = reranker.predict(pairs)
        except Exception:
            self._reranker_failed = True
            self._reranker = None
            return

        for idx, item in enumerate(candidates):
            score = float(raw_scores[idx]) if idx < len(raw_scores) else 0.0
            item["rerank"] = 1.0 / (1.0 + math.exp(-score))

    def _blend_with_reranker(self, base_score: float, rerank_score: float) -> float:
        if not self.use_reranker or rerank_score <= 0:
            return base_score
        return (1.0 - self.reranker_weight) * base_score + self.reranker_weight * rerank_score

    def _score_doc(self, stem: str, text: str, terms: set[str]) -> float:
        if not terms:
            return 0.0

        stem_tokens = self._tokenize(stem.replace("_", " "))
        text_tokens = self._tokenize(text)
        text_blob = " ".join(text_tokens)

        score = 0.0
        for term in terms:
            if term in stem_tokens:
                score += self.stem_match_score
            if term in text_tokens:
                score += self.token_match_score
            elif term in text_blob:
                score += self.blob_match_score

        score += min(0.5, self.length_norm_divisor / max(self.length_norm_divisor, float(len(text))))
        return score

    def _tokenize(self, text: str) -> set[str]:
        raw = self._tokenize_spacy(text) if self.use_spacy else []
        if not raw:
            raw = [t.lower() for t in self._TOKEN_RE.findall(text or "")]

        normalized = set(raw)
        for token in raw:
            if len(token) < 2:
                continue
            stemmed = self._stem(token)
            if stemmed != token:
                normalized.add(stemmed)
        return normalized

    def _tokenize_spacy(self, text: str) -> list[str]:
        nlp = self._get_spacy_nlp()
        if nlp is None or not text:
            return []

        out: list[str] = []
        try:
            for token in nlp(text):
                if token.is_space or token.is_punct:
                    continue
                lemma = (token.lemma_ or token.text).strip().lower()
                if len(lemma) >= 2:
                    out.append(lemma)
        except Exception:
            self._spacy_failed = True
            self._nlp = None
            return []
        return out

    def _get_spacy_nlp(self) -> Any | None:
        if self._spacy_failed or not self.use_spacy:
            return None
        if self._nlp is not None:
            return self._nlp

        try:
            import spacy
        except Exception:
            self._spacy_failed = True
            return None

        model_candidates = [self.spacy_model] + self.spacy_fallback_models
        for model_name in model_candidates:
            if not model_name:
                continue
            try:
                self._nlp = spacy.load(model_name)
                return self._nlp
            except Exception:
                continue

        try:
            self._nlp = spacy.blank("xx")
            return self._nlp
        except Exception:
            self._spacy_failed = True
            self._nlp = None
            return None

    def _get_embedder(self) -> Any | None:
        if self._embedder_failed or not self.use_embeddings:
            return None
        if self._embedder is not None:
            return self._embedder
        if not self.embedding_model:
            self._embedder_failed = True
            return None

        try:
            sentence_transformers = importlib.import_module("sentence_transformers")
            SentenceTransformer = getattr(sentence_transformers, "SentenceTransformer")
            device = "cpu" if self.cpu_only else os.getenv("RETRIEVER_DEVICE", "cpu")
            model_kwargs = {}
            if self.embedding_backend == "openvino" and self.use_quantized:
                model_kwargs = {
                    "backend": "openvino",
                    "model_kwargs": {"file_name": "openvino_model_qint8_quantized.xml"},
                }
            self._embedder = SentenceTransformer(self.embedding_model, device=device, **model_kwargs)
            return self._embedder
        except Exception:
            self._embedder_failed = True
            self._embedder = None
            return None

    def _get_reranker(self) -> Any | None:
        if self._reranker_failed or not self.use_reranker:
            return None
        if self._reranker is not None:
            return self._reranker
        if not self.reranker_model:
            self._reranker_failed = True
            return None

        try:
            sentence_transformers = importlib.import_module("sentence_transformers")
            CrossEncoder = getattr(sentence_transformers, "CrossEncoder")
            device = "cpu" if self.cpu_only else os.getenv("RETRIEVER_DEVICE", "cpu")
            self._reranker = CrossEncoder(self.reranker_model, device=device)
            return self._reranker
        except Exception:
            self._reranker_failed = True
            self._reranker = None
            return None

    def _get_networkx(self) -> Any | None:
        if self._networkx_failed:
            return None
        if self._networkx is not None:
            return self._networkx
        try:
            self._networkx = importlib.import_module("networkx")
            return self._networkx
        except Exception:
            self._networkx_failed = True
            self._networkx = None
            return None

    @staticmethod
    def _encode_text(embedder: Any, text: str) -> list[float]:
        try:
            vector = embedder.encode([text], normalize_embeddings=True)
        except Exception:
            return []
        if vector is None or len(vector) == 0:
            return []
        return [float(v) for v in vector[0]]

    @staticmethod
    def _cosine_similarity(left: list[float], right: list[float] | None) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0
        dot = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(v * v for v in left))
        right_norm = math.sqrt(sum(v * v for v in right))
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return dot / (left_norm * right_norm)

    @staticmethod
    def _env_bool(name: str, default: bool) -> bool:
        raw = os.getenv(name)
        if raw is None:
            return default
        return raw.strip().lower() in {"1", "true", "yes", "on"}

    def _read_env_str(self, name: str) -> str:
        raw = os.getenv(name)
        if raw is None:
            return ""
        return raw.strip()

    def _read_env_int(self, name: str, fallback: int) -> int:
        raw = os.getenv(name)
        if raw is None or not raw.strip():
            return fallback
        try:
            return int(raw.strip())
        except Exception:
            self.config_errors.append(f"retriever_config: invalid value for env {name}: {raw!r}")
            return fallback

    def _read_env_float(self, name: str, fallback: float) -> float:
        raw = os.getenv(name)
        if raw is None or not raw.strip():
            return fallback
        try:
            return float(raw.strip())
        except Exception:
            self.config_errors.append(f"retriever_config: invalid value for env {name}: {raw!r}")
            return fallback

    @staticmethod
    def _read_env_int_optional(name: str, fallback: int) -> int:
        raw = os.getenv(name)
        if raw is None or not raw.strip():
            return fallback
        try:
            return int(raw.strip())
        except Exception:
            return fallback

    @staticmethod
    def _read_env_float_optional(name: str, fallback: float) -> float:
        raw = os.getenv(name)
        if raw is None or not raw.strip():
            return fallback
        try:
            return float(raw.strip())
        except Exception:
            return fallback

    def _expand_terms(self, terms: set[str]) -> set[str]:
        expanded = set(terms)
        for term in list(terms):
            if term in self.synonyms:
                expanded.update(self.synonyms[term])
        return expanded

    @staticmethod
    def _stem(token: str) -> str:
        ru_suffixes = (
            "ами",
            "ями",
            "ого",
            "ему",
            "ому",
            "иях",
            "иях",
            "ия",
            "ие",
            "ий",
            "ой",
            "ая",
            "ое",
            "ые",
            "ов",
            "ев",
            "ам",
            "ям",
            "ах",
            "ях",
            "ом",
            "ем",
            "а",
            "я",
            "ы",
            "и",
            "е",
            "у",
            "ю",
        )
        en_suffixes = ("ing", "ed", "es", "s")

        if len(token) > 5:
            for suffix in ru_suffixes:
                if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                    return token[: -len(suffix)]
        if len(token) > 4:
            for suffix in en_suffixes:
                if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                    return token[: -len(suffix)]
        return token
