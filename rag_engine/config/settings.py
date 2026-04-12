from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    
    VERSION: str = "1.0.0"
    
    # LLM Configuration
    DEFAULT_LLM_PROVIDER: str = "ollama"
    DEFAULT_MODEL: str = "qwen2.5-coder"
    LLM_TEMPERATURE: float = 0.1
    
    # Ollama
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder"
    OLLAMA_NUM_CTX: int = 4096
    OLLAMA_NUM_PREDICT: int = 256
    
    # OpenRouter (fallback)
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "qwen/qwen2.5-coder-7b-instruct"
    
    # Embeddings
    EMBEDDING_MODEL: str = "nomic-embed-text"
    EMBEDDING_DIMENSION: int = 768
    
    # ChromaDB
    CHROMADB_HOST: str = "localhost"
    CHROMADB_PORT: int = 8000
    
    # Context limits
    CONTEXT_WINDOW: int = 4096
    MAX_TOKENS_BEFORE_SUMMARY: int = 3200
    MEMORY_COMPRESSION_THRESHOLD_PCT: float = 70.0
    LLM_COMPRESSION_THRESHOLD_PCT: float = 85.0
    LLM_COMPRESSION_TARGET_PCT: float = 80.0
    MEMORY_COMPRESSION_MESSAGES_TO_KEEP: int = 2
    
    # SGR Planning
    ENABLE_SGR_PLANNING: bool = True
    FORCE_TOOL_CHOICE: bool = True
    
    # Retrieval
    TOP_K_EXAMPLES: int = 5
    RETRIEVAL_TOP_K: int = 5
    
    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8080


@lru_cache
def get_settings() -> Settings:
    return Settings()