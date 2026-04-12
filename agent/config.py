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
        self.ollama_timeout_sec = self._require_int("OLLAMA_TIMEOUT_SEC")
        self.ollama_retry_attempts = self._require_int("OLLAMA_RETRY_ATTEMPTS")
        self.ollama_retry_base_delay_sec = self._require_float("OLLAMA_RETRY_BASE_DELAY_SEC")
        self.ollama_retry_backoff_factor = self._require_float("OLLAMA_RETRY_BACKOFF_FACTOR")
        self.ollama_retry_jitter_sec = self._require_float("OLLAMA_RETRY_JITTER_SEC")
        self.max_refine_steps = self._require_int("MAX_REFINE_STEPS")
        self.refine_repeat_state_limit = self._require_int("REFINE_REPEAT_STATE_LIMIT")
        self.refine_same_code_limit = self._require_int("REFINE_SAME_CODE_LIMIT")
        self.top_k_examples = self._require_int("TOP_K_EXAMPLES")
        self.ollama_retryable_status_codes = self._require_int_list("OLLAMA_RETRYABLE_STATUS_CODES")
        self.context_compact_max_chars = self._read_optional_int("CONTEXT_COMPACT_MAX_CHARS", 7000)
        self.context_compact_keep_recent = self._read_optional_int("CONTEXT_COMPACT_KEEP_RECENT", 4)
        self.memory_enabled = self._read_optional_bool("MEMORY_ENABLED", False)
        self.memory_provider = self._read_optional_str("MEMORY_PROVIDER", "")
        self.memory_model = self._read_optional_str("MEMORY_MODEL", "")
        self.memory_storage_path = self._read_optional_str("MEMORY_STORAGE_PATH", "./data/memory")
        self.memory_user_id_prefix = self._read_optional_str("MEMORY_USER_ID_PREFIX", "session")
        self.memory_operation_mode = self._read_optional_str("MEMORY_OPERATION_MODE", "lightweight")
        self.memory_provider_host = self._read_optional_str("MEMORY_PROVIDER_HOST", "")

        if self.memory_enabled:
            if not self.memory_provider:
                self._errors.append("agent_config: missing required env MEMORY_PROVIDER when MEMORY_ENABLED=true")
            if not self.memory_model:
                self._errors.append("agent_config: missing required env MEMORY_MODEL when MEMORY_ENABLED=true")

    def get_runtime_config_errors(self) -> list[str]:
        return list(self._errors)

    def _require_str(self, name: str) -> str:
        value = os.getenv(name)
        if value is None or not value.strip():
            self._errors.append(f"agent_config: missing required env {name}")
            return ""
        return value.strip()

    def _require_int(self, name: str) -> int:
        return self._require_typed(name, int, 0)

    def _require_float(self, name: str) -> float:
        return self._require_typed(name, float, 0.0)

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
            self._errors.append(f"agent_config: missing required env {name}")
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

    def _read_optional_bool(self, name: str, fallback: bool) -> bool:
        value = os.getenv(name)
        if value is None or not value.strip():
            return fallback
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
        self._errors.append(f"agent_config: invalid boolean for env {name}: {value!r}")
        return fallback

    def _read_optional_str(self, name: str, fallback: str) -> str:
        value = os.getenv(name)
        if value is None:
            return fallback
        stripped = value.strip()
        return stripped if stripped else fallback


settings = Settings()
