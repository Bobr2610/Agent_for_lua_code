from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    
    APP_VERSION: str = "1.0.0"
    
    # LLM Configuration
    DEFAULT_LLM_PROVIDER: str = "ollama"
    DEFAULT_MODEL: str = "qwen2.5-coder"
    LLM_TEMPERATURE: float = 0.1
    
    # Ollama
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder"
    OLLAMA_NUM_CTX: int = 4096
    OLLAMA_NUM_PREDICT: int = 256
    OLLAMA_BATCH: int = 4
    OLLAMA_PARALLEL: int = 4
    OLLAMA_NUM_THREADS: int = 0
    OLLAMA_NUM_GPU_LAYERS: int = 0
    
    # Ollama retries - increased for long generation (10+ minutes)
    OLLAMA_TIMEOUT_SEC: float = 900.0
    OLLAMA_RETRY_ATTEMPTS: int = 3
    OLLAMA_RETRY_BASE_DELAY_SEC: float = 1.0
    OLLAMA_RETRY_BACKOFF_FACTOR: float = 2.0
    OLLAMA_RETRY_JITTER_SEC: float = 0.5
    OLLAMA_RETRYABLE_STATUS_CODES: str = "429,500,502,503,504"
    
    @field_validator("OLLAMA_TIMEOUT_SEC")
    @classmethod
    def validate_timeout(cls, v: float) -> float:
        if v < 600:
            raise ValueError("OLLAMA_TIMEOUT_SEC must be >= 600 for 10+ min generation")
        return v
    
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

    @property
    def ollama_retryable_status_codes_set(self) -> set[int]:
        return {int(x.strip()) for x in self.OLLAMA_RETRYABLE_STATUS_CODES.split(",") if x.strip().isdigit()}


@lru_cache
def get_settings() -> Settings:
    return Settings()