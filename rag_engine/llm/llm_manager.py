import logging
import random
import time
from abc import ABC, abstractmethod
from typing import Any, Iterator

import httpx

from rag_engine.config.settings import get_settings

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, **kwargs: Any) -> dict:
        pass

    @abstractmethod
    def generate_stream(self, prompt: str, **kwargs: Any) -> Iterator[dict]:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass


class OllamaProvider(LLMProvider):
    def __init__(self) -> None:
        cfg = get_settings()
        self.base_url = cfg.OLLAMA_BASE_URL.rstrip("/")
        self.model = cfg.OLLAMA_MODEL

    @property
    def name(self) -> str:
        return "ollama"

    def _build_options(self) -> dict:
        cfg = get_settings()
        opts = {
            "num_ctx": cfg.OLLAMA_NUM_CTX,
            "num_predict": cfg.OLLAMA_NUM_PREDICT,
            "batch": cfg.OLLAMA_BATCH,
            "parallel": cfg.OLLAMA_PARALLEL,
        }
        if cfg.OLLAMA_NUM_THREADS:
            opts["num_threads"] = cfg.OLLAMA_NUM_THREADS
        if cfg.OLLAMA_NUM_GPU_LAYERS:
            opts["num_gpu"] = cfg.OLLAMA_NUM_GPU_LAYERS
        return opts

    def generate(self, prompt: str, **kwargs: Any) -> dict:
        cfg = get_settings()
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": self._build_options(),
        }

        attempts = max(1, cfg.OLLAMA_RETRY_ATTEMPTS)
        last_error = ""

        for attempt in range(1, attempts + 1):
            try:
                with httpx.Client(timeout=cfg.OLLAMA_TIMEOUT_SEC) as client:
                    resp = client.post(f"{self.base_url}/api/generate", json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    return {
                        "text": (data.get("response") or "").strip(),
                        "provider": self.name,
                        "model": self.model,
                        "attempts": attempt,
                        "error": "",
                    }
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout) as err:
                last_error = str(err)
                if attempt == attempts:
                    break
                self._sleep_before_retry(attempt, cfg)
            except httpx.HTTPStatusError as err:
                last_error = str(err)
                if not self._is_retryable_status(err.response.status_code, cfg) or attempt == attempts:
                    break
                self._sleep_before_retry(attempt, cfg)
            except Exception as err:
                last_error = str(err)
                break

        return {
            "text": "",
            "provider": self.name,
            "model": self.model,
            "attempts": attempts,
            "error": last_error,
        }

    def generate_stream(self, prompt: str, **kwargs: Any) -> Iterator[dict]:
        cfg = get_settings()
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "options": self._build_options(),
        }

        try:
            with httpx.Client(timeout=cfg.OLLAMA_TIMEOUT_SEC) as client:
                with client.stream("POST", f"{self.base_url}/api/generate", json=payload) as resp:
                    resp.raise_for_status()
                    for line in resp.iter_lines():
                        if line:
                            try:
                                data = {"text": "", "done": False}
                                data = {"text": data.get("response", ""), "done": data.get("done", False)}
                            except Exception:
                                continue
                            yield data
        except Exception as e:
            logger.error(f"Ollama stream error: {e}")
            yield {"text": "", "error": str(e), "done": True}

    def _sleep_before_retry(self, attempt: int, cfg: Any = None) -> None:
        if cfg is None:
            cfg = get_settings()
        base = cfg.OLLAMA_RETRY_BASE_DELAY_SEC
        factor = cfg.OLLAMA_RETRY_BACKOFF_FACTOR
        jitter = cfg.OLLAMA_RETRY_JITTER_SEC
        delay = base * (factor ** max(0, attempt - 1))
        delay = delay + random.uniform(0, max(0.0, jitter))
        time.sleep(delay)

    @staticmethod
    def _is_retryable_status(status_code: int, cfg: Any = None) -> bool:
        if cfg is None:
            cfg = get_settings()
        return status_code in cfg.ollama_retryable_status_codes_set


class LLMManager:
    def __init__(self) -> None:
        self.providers: list[LLMProvider] = []
        self._init_providers()

    def _init_providers(self) -> None:
        cfg = get_settings()
        if cfg.OLLAMA_BASE_URL:
            self.providers.append(OllamaProvider())
            logger.info("Initialized Ollama provider")

        if not self.providers:
            logger.warning("No LLM providers configured, using fallback")

    @property
    def primary_provider(self) -> LLMProvider | None:
        return self.providers[0] if self.providers else None

    def generate(self, prompt: str, provider: str | None = None, **kwargs: Any) -> dict:
        if provider:
            for p in self.providers:
                if p.name == provider:
                    return p.generate(prompt, **kwargs)

        for p in self.providers:
            result = p.generate(prompt, **kwargs)
            if not result.get("error"):
                return result

        return {"text": "", "error": "All providers failed", "provider": "none"}

    def generate_stream(self, prompt: str, provider: str | None = None, **kwargs: Any) -> Iterator[dict]:
        if provider:
            for p in self.providers:
                if p.name == provider:
                    yield from p.generate_stream(prompt, **kwargs)
                    return

        for p in self.providers:
            success = False
            for result in p.generate_stream(prompt, **kwargs):
                yield result
                if result.get("done"):
                    if not result.get("error"):
                        success = True
                    break
            if success:
                return

        yield {"text": "", "error": "All providers failed", "done": True}


_llm_manager_instance: LLMManager | None = None


def get_llm_manager() -> LLMManager:
    """Get or create LLM manager singleton."""
    global _llm_manager_instance
    if _llm_manager_instance is None:
        _llm_manager_instance = LLMManager()
    return _llm_manager_instance