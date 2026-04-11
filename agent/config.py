from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b-instruct-q4_K_M")
    ollama_num_ctx: int = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
    ollama_num_predict: int = int(os.getenv("OLLAMA_NUM_PREDICT", "256"))
    ollama_timeout_sec: int = int(os.getenv("OLLAMA_TIMEOUT_SEC", "60"))
    ollama_retry_attempts: int = int(os.getenv("OLLAMA_RETRY_ATTEMPTS", "3"))
    ollama_retry_base_delay_sec: float = float(os.getenv("OLLAMA_RETRY_BASE_DELAY_SEC", "0.5"))
    ollama_retry_backoff_factor: float = float(os.getenv("OLLAMA_RETRY_BACKOFF_FACTOR", "2.0"))
    ollama_retry_jitter_sec: float = float(os.getenv("OLLAMA_RETRY_JITTER_SEC", "0.2"))
    max_refine_steps: int = int(os.getenv("MAX_REFINE_STEPS", "3"))
    refine_repeat_state_limit: int = int(os.getenv("REFINE_REPEAT_STATE_LIMIT", "1"))
    refine_same_code_limit: int = int(os.getenv("REFINE_SAME_CODE_LIMIT", "2"))
    top_k_examples: int = int(os.getenv("TOP_K_EXAMPLES", "3"))


settings = Settings()
