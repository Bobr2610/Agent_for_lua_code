import os
from pathlib import Path
import chromadb
from loguru import logger
from sentence_transformers import SentenceTransformer

class Retriever:
    def __init__(self) -> None:
        self.kb_dir = Path(os.environ.get("KB_DIR", str(Path(__file__).resolve().parents[2] / "kb")))
        self.index_dir = self.kb_dir / "index_store"
        self.collection_name = "lua_templates"
        
        try:
            logger.info("Initializing Retriever ChromaDB client...")
            self.client = chromadb.PersistentClient(path=str(self.index_dir))
            self.collection = self.client.get_collection(name=self.collection_name)
            
            logger.info("Loading Retriever SentenceTransformer model...")
            self.model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
        except Exception as e:
            logger.error(f"Failed to initialize Retriever: {e}")
            self.collection = None
            self.model = None

    def top_k(self, prompt: str, k: int = 3) -> list[str]:
        if not self.collection or not self.model:
            logger.warning("Retriever not initialized properly (perhaps no index?), returning empty list.")
            return []
            
        try:
            logger.debug(f"Retriever searching for prompt: '{prompt}'...")
            query_embedding = self.model.encode(prompt).tolist()
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=k
            )
            
            docs: list[str] = results.get("documents", [[]])[0]
            logger.debug(f"Found {len(docs)} matching documents.")
            return docs
            
        except Exception as e:
            logger.error(f"Error querying ChromaDB: {e}")
            return []
