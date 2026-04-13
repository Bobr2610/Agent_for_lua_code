import warnings
warnings.filterwarnings("ignore")

import json
import os
import re
from pathlib import Path
from hashlib import md5
from typing import Any
from loguru import logger
from sentence_transformers import SentenceTransformer


TOKEN_RE = re.compile(r"[a-zA-Zа-яА-Я0-9_]+")

KB_DIR = Path(os.environ.get("KB_DIR", "/app/kb"))
TEMPLATES_DIR = KB_DIR / "templates"
INDEX_DIR = KB_DIR / "index_store"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except Exception:
        return default


def _load_ignore_dirs(path: Path) -> set[str]:
    if not path.exists():
        return set()
    out: set[str] = set()
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            item = line.strip()
            if item and not item.startswith("#"):
                out.add(item)
    except Exception:
        return set()
    return out


def _is_ignored_path(path: Path, ignore_dirs: set[str]) -> bool:
    return any(part in ignore_dirs for part in path.parts)


def _tokenize(text: str) -> set[str]:
    return {tok.lower() for tok in TOKEN_RE.findall(text or "") if len(tok) >= 2}


def _stable_point_id(doc_id: str) -> int:
    return int(md5(doc_id.encode("utf-8")).hexdigest()[:16], 16)


def _load_docs(index_root: Path, templates_dir: Path, extensions: set[str], chunk_lines: int, chunk_overlap: int, ignore_dirs: set[str]) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []

    if templates_dir.exists():
        for file_path in templates_dir.glob("*.lua"):
            try:
                content = file_path.read_text(encoding="utf-8")
            except Exception:
                continue
            if not content.strip():
                continue
            docs.append({"id": f"template:{file_path.name}", "name": file_path.name, "stem": file_path.stem, "text": content})

    if not index_root.exists():
        return docs

    for file_path in index_root.rglob("*"):
        if not file_path.is_file() or file_path.suffix.lower() not in extensions:
            continue
        if _is_ignored_path(file_path, ignore_dirs):
            continue

        try:
            raw = file_path.read_text(encoding="utf-8")
        except Exception:
            continue

        lines = raw.splitlines()
        if not lines:
            continue

        rel_name = str(file_path.relative_to(index_root)).replace("\\", "/")
        if len(lines) <= chunk_lines:
            docs.append({"id": f"file:{rel_name}:1", "name": rel_name, "stem": file_path.stem, "text": raw})
            continue

        step = max(1, chunk_lines - chunk_overlap)
        for start in range(0, len(lines), step):
            end = min(len(lines), start + chunk_lines)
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


def _build_graph(docs: list[dict[str, Any]]) -> Any | None:
    try:
        import networkx as nx
    except Exception:
        return None

    graph = nx.Graph()
    stem_index: dict[str, set[str]] = {}
    basename_index: dict[str, set[str]] = {}
    file_chunks: dict[str, list[tuple[int, str]]] = {}

    for doc in docs:
        doc_id = str(doc["id"])
        doc_name = str(doc["name"])
        stem = str(doc["stem"]).lower()

        graph.add_node(doc_id, name=doc_name)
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
            graph.add_edge(chunks[idx][1], chunks[idx + 1][1], relation="next_chunk")

    for ids in stem_index.values():
        id_list = list(ids)
        for idx in range(len(id_list) - 1):
            graph.add_edge(id_list[idx], id_list[idx + 1], relation="same_stem")

    token_index: dict[str, set[str]] = {}
    for token, ids in stem_index.items():
        if len(token) >= 3:
            token_index[token] = ids
    for token, ids in basename_index.items():
        for tok in _tokenize(token.replace(".", " ").replace("_", " ")):
            if len(tok) >= 3:
                token_index.setdefault(tok, set()).update(ids)

    for doc in docs:
        doc_id = str(doc["id"])
        for tok in _tokenize(str(doc["text"])):
            linked_ids = token_index.get(tok)
            if not linked_ids:
                continue
            for linked_id in linked_ids:
                if linked_id != doc_id:
                    graph.add_edge(doc_id, linked_id, relation="token")

    return graph

def run_ingestion():
    project_root = Path(os.environ.get("PROJECT_ROOT", "/app")).resolve()
    index_root_raw = os.environ.get("RETRIEVER_INDEX_ROOT", ".")
    index_root = (project_root / index_root_raw).resolve() if not Path(index_root_raw).is_absolute() else Path(index_root_raw).resolve()

    templates_raw = os.environ.get("RETRIEVER_TEMPLATES_DIR", str(TEMPLATES_DIR))
    templates_dir = (project_root / templates_raw).resolve() if not Path(templates_raw).is_absolute() else Path(templates_raw).resolve()

    ext_raw = os.environ.get("RETRIEVER_INDEX_EXTENSIONS", ".lua,.py,.md,.txt,.yml,.yaml")
    extensions = {
        ext.strip().lower() if ext.strip().startswith(".") else f".{ext.strip().lower()}"
        for ext in ext_raw.split(",")
        if ext.strip()
    }
    chunk_lines = max(20, _env_int("RETRIEVER_INDEX_CHUNK_LINES", 80))
    chunk_overlap = max(0, _env_int("RETRIEVER_INDEX_CHUNK_OVERLAP_LINES", 16))
    if chunk_overlap >= chunk_lines:
        chunk_overlap = max(0, chunk_lines // 4)

    ignore_dirs_raw = os.environ.get("RETRIEVER_IGNORE_DIRS_PATH", "kb/retriever/ignore_dirs.txt")
    ignore_dirs_path = (project_root / ignore_dirs_raw).resolve() if not Path(ignore_dirs_raw).is_absolute() else Path(ignore_dirs_raw).resolve()
    ignore_dirs = _load_ignore_dirs(ignore_dirs_path)

    logger.info("Reading codebase chunks for ingestion...")
    docs = _load_docs(index_root, templates_dir, extensions, chunk_lines, chunk_overlap, ignore_dirs)
    if not docs:
        logger.info("No valid documents found for ingestion.")
        return

    embedding_model = os.environ.get("RETRIEVER_EMBEDDING_MODEL", "").strip() or "BAAI/bge-small-en-v1.5"
    embedding_backend = os.environ.get("RETRIEVER_EMBEDDING_BACKEND", "openvino").strip() or "openvino"
    use_quantized = _env_bool("RETRIEVER_EMBEDDING_USE_QUANTIZED", True)
    device = "cpu" if _env_bool("RETRIEVER_CPU_ONLY", True) else os.environ.get("RETRIEVER_DEVICE", "cpu")
    logger.info(f"Initializing SentenceTransformer model ({embedding_model}) on {device}...")
    model_kwargs = {}
    if embedding_backend == "openvino" and use_quantized:
        model_kwargs = {
            "backend": "openvino",
            "model_kwargs": {"file_name": "openvino_model_qint8_quantized.xml"},
        }
    embedder = SentenceTransformer(embedding_model, device=device, **model_kwargs)

    texts = [item["text"] for item in docs]
    logger.info(f"Embedding {len(texts)} chunks...")
    vectors = embedder.encode(texts, normalize_embeddings=True, show_progress_bar=False)

    graph = _build_graph(docs)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    if graph is not None:
        try:
            import networkx as nx

            graph_path = INDEX_DIR / "code_graph.json"
            graph_data = nx.node_link_data(graph)
            graph_path.write_text(json.dumps(graph_data, ensure_ascii=False), encoding="utf-8")
            logger.info(f"Saved code graph to {graph_path}")
        except Exception as e:
            logger.warning(f"Failed to persist code graph: {e}")

    enable_qdrant = _env_bool("RETRIEVER_ENABLE_QDRANT", False)
    qdrant_url = os.environ.get("RETRIEVER_QDRANT_URL", "").strip()
    qdrant_collection = os.environ.get("RETRIEVER_QDRANT_COLLECTION", "").strip() or "codebase_chunks"
    qdrant_timeout = _env_int("RETRIEVER_QDRANT_TIMEOUT_SEC", 6)

    if not enable_qdrant:
        logger.info("RETRIEVER_ENABLE_QDRANT=false, ingestion finished without vector DB upsert.")
        return
    if not qdrant_url:
        logger.warning("Qdrant is enabled but RETRIEVER_QDRANT_URL is empty. Skipping upsert.")
        return

    vector_size = len(vectors[0]) if len(vectors) > 0 else 0
    if vector_size <= 0:
        logger.warning("No vectors generated. Skipping Qdrant upsert.")
        return

    try:
        from rag_engine.kb.vector_store.qdrant_client import QdrantStore, QdrantConfig, VectorPoint
        from qdrant_client import models
    except Exception as e:
        logger.error(f"qdrant-client is not available: {e}")
        return

    config = QdrantConfig(
        url=qdrant_url,
        collection=qdrant_collection,
        timeout_sec=qdrant_timeout,
        enable=True,
    )
    store = QdrantStore(config)

    if not store.connect():
        logger.error("QdrantStore: failed to connect")
        return

    if not store.ensure_collection(vector_size):
        logger.error("QdrantStore: failed to ensure collection")
        return

    points = []
    for idx, doc in enumerate(docs):
        point_id = int(md5(str(doc["id"]).encode("utf-8")).hexdigest()[:16], 16)
        points.append(
            VectorPoint(
                id=point_id,
                vector=[float(v) for v in vectors[idx]],
                payload={"doc_id": doc["id"], "name": doc["name"], "stem": doc["stem"]},
            )
        )

    logger.info(f"Upserting {len(points)} vectors into Qdrant collection '{qdrant_collection}'...")
    if store.upsert_batch(points, wait=False):
        logger.info(f"Ingestion complete: {len(points)} vectors indexed.")
    else:
        logger.error("Failed to upsert vectors to Qdrant")

if __name__ == "__main__":
    run_ingestion()
