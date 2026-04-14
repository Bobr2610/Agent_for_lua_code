import os
from typing import Callable

from dotenv import load_dotenv


class Settings:
    def __init__(self) -> None:
        load_dotenv()
        if not os.getenv("OLLAMA_BASE_URL") and os.path.exists(".env.example"):
            load_dotenv(".env.example", override=False)
        self._errors: list[str] = []

        self.ollama_base_url = self._require_str("OLLAMA_BASE_URL")
        self.ollama_model = self._require_str("OLLAMA_MODEL")
        self.ollama_num_ctx = self._require_int("OLLAMA_NUM_CTX")
        self.ollama_num_predict = self._require_int("OLLAMA_NUM_PREDICT")
        self.ollama_batch = self._require_int("OLLAMA_BATCH")
        self.ollama_parallel = self._require_int("OLLAMA_PARALLEL")
        self.ollama_timeout_sec = self._require_int("OLLAMA_TIMEOUT_SEC", 900)
        self.ollama_retry_attempts = self._require_int("OLLAMA_RETRY_ATTEMPTS")
        self.ollama_retry_base_delay_sec = self._require_float("OLLAMA_RETRY_BASE_DELAY_SEC", 1.0)
        self.ollama_retry_backoff_factor = self._require_float("OLLAMA_RETRY_BACKOFF_FACTOR", 2.0)
        self.ollama_retry_jitter_sec = self._require_float("OLLAMA_RETRY_JITTER_SEC", 0.5)
        self.max_refine_steps = self._require_int("MAX_REFINE_STEPS")
        self.refine_repeat_state_limit = self._require_int("REFINE_REPEAT_STATE_LIMIT")
        self.refine_same_code_limit = self._require_int("REFINE_SAME_CODE_LIMIT")
        self.top_k_examples = self._require_int("TOP_K_EXAMPLES")
        self.ollama_retryable_status_codes = self._require_int_list("OLLAMA_RETRYABLE_STATUS_CODES")
        self.context_compact_max_chars = self._read_optional_int("CONTEXT_COMPACT_MAX_CHARS", 7000)
        self.context_compact_keep_recent = self._read_optional_int("CONTEXT_COMPACT_KEEP_RECENT", 4)
        self.ollama_num_threads = self._read_optional_int("OLLAMA_NUM_THREADS", 0)
        self.ollama_num_gpu_layers = self._read_optional_int("OLLAMA_NUM_GPU_LAYERS", 0)

    def get_runtime_config_errors(self) -> list[str]:
        return list(self._errors)

    def _require_str(self, name: str) -> str:
        value = os.getenv(name)
        if value is None or not value.strip():
            self._errors.append(f"agent_config: missing required env {name}")
            return ""
        return value.strip()

    def _require_int(self, name: str, fallback: int | None = None) -> int:
        value = os.getenv(name)
        if value is None or not value.strip():
            if fallback is not None:
                return fallback
            self._errors.append(f"agent_config: missing required env {name}")
            return 0
        try:
            return int(value.strip())
        except Exception:
            self._errors.append(f"agent_config: invalid value for env {name}: {value!r}")
            return 0

    def _require_float(self, name: str, fallback: float | None = None) -> float:
        value = os.getenv(name)
        if value is None or not value.strip():
            if fallback is not None:
                return fallback
            self._errors.append(f"agent_config: missing required env {name}")
            return 0.0
        try:
            return float(value.strip())
        except Exception:
            self._errors.append(f"agent_config: invalid value for env {name}: {value!r}")
            return 0.0

    def _require_int_list(self, name: str) -> list[int]:
        value = os.getenv(name)
        if value is None or not value.strip():
            self._errors.append(f"agent_config: missing required env {name}")
            return []

        parsed: list[int] = []
        for item in value.split(","):
            token = item.strip()
            if not token:
                continue
            try:
                parsed.append(int(token))
            except Exception:
                self._errors.append(f"agent_config: invalid status code in {name}: {token!r}")
        return parsed

    def _require_typed(self, name: str, caster: Callable[[str], int | float], fallback: int | float) -> int | float:
        value = os.getenv(name)
        if value is None or not value.strip():
            return fallback
        try:
            return caster(value.strip())
        except Exception:
            self._errors.append(f"agent_config: invalid value for env {name}: {value!r}")
            return fallback

    def _read_optional_int(self, name: str, fallback: int) -> int:
        value = os.getenv(name)
        if value is None or not value.strip():
            return fallback
        try:
            return int(value.strip())
        except Exception:
            self._errors.append(f"agent_config: invalid value for env {name}: {value!r}")
            return fallback

    def _read_optional_float(self, name: str, fallback: float) -> float:
        value = os.getenv(name)
        if value is None or not value.strip():
            return fallback
        try:
            return float(value.strip())
        except Exception:
            self._errors.append(f"agent_config: invalid value for env {name}: {value!r}")
            return fallback


settings = Settings()
