import warnings
warnings.filterwarnings("ignore")

import os
from pathlib import Path
from loguru import logger
import chromadb
from sentence_transformers import SentenceTransformer

KB_DIR = Path(os.environ.get("KB_DIR", "/app/kb"))
TEMPLATES_DIR = KB_DIR / "templates"
INDEX_DIR = KB_DIR / "index_store"

def run_ingestion():
    if not TEMPLATES_DIR.exists():
        logger.warning(f"Templates directory not found: {TEMPLATES_DIR}")
        return

    logger.info("Initializing SentenceTransformer model (all-MiniLM-L6-v2) on CPU...")
    # This automatically downloads ~80MB on first run. To be strictly offline, 
    # one would pre-download, but downloading once on build/start is allowed.
    model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

    logger.info(f"Initializing ChromaDB in {INDEX_DIR}...")
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(INDEX_DIR))

    collection_name = "lua_templates"
    
    # Try getting existing, or create
    try:
        collection = client.get_collection(name=collection_name)
        logger.info(f"Collection {collection_name} exists, removing to rebuild...")
        client.delete_collection(name=collection_name)
    except Exception:
        pass
        
    collection = client.create_collection(name=collection_name)

    documents = []
    ids = []
    metadatas = []

    logger.info("Reading Lua templates...")
    for idx, file_path in enumerate(TEMPLATES_DIR.glob("*.lua")):
        try:
            content = file_path.read_text(encoding="utf-8")
            if not content.strip():
                continue
            documents.append(content)
            ids.append(f"template_{idx}_{file_path.name}")
            metadatas.append({"filename": file_path.name})
            logger.debug(f"Loaded {file_path.name}")
        except Exception as e:
            logger.error(f"Error reading {file_path}: {e}")

    if not documents:
        logger.info("No valid documents found to index.")
        return

    logger.info(f"Embedding {len(documents)} documents...")
    embeddings = model.encode(documents, show_progress_bar=False)
    
    logger.info("Adding documents to ChromaDB collection...")
    collection.add(
        embeddings=embeddings.tolist(),
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )
    logger.info("Ingestion complete. Local index is ready.")

if __name__ == "__main__":
    run_ingestion()
