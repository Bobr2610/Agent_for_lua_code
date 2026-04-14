import json
import logging
import random
import time
from abc import ABC, abstractmethod
from typing import Any, Iterator

import httpx

from agent.core.config import settings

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
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model

    @property
    def name(self) -> str:
        return "ollama"

    def _build_options(self) -> dict:
        opts = {
            "num_ctx": settings.ollama_num_ctx,
            "num_predict": settings.ollama_num_predict,
            "batch": settings.ollama_batch,
            "parallel": settings.ollama_parallel,
        }
        if settings.ollama_num_threads:
            opts["num_threads"] = settings.ollama_num_threads
        if settings.ollama_num_gpu_layers:
            opts["num_gpu"] = settings.ollama_num_gpu_layers
        return opts

    def generate(self, prompt: str, **kwargs: Any) -> dict:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": self._build_options(),
        }

        attempts = max(1, settings.ollama_retry_attempts)
        last_error = ""

        for attempt in range(1, attempts + 1):
            try:
                with httpx.Client(timeout=settings.ollama_timeout_sec) as client:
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
                self._sleep_before_retry(attempt)
            except httpx.HTTPStatusError as err:
                last_error = str(err)
                if not self._is_retryable_status(err.response.status_code) or attempt == attempts:
                    break
                self._sleep_before_retry(attempt)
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
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "options": self._build_options(),
        }

        try:
            with httpx.Client(timeout=settings.ollama_timeout_sec) as client:
                with client.stream("POST", f"{self.base_url}/api/generate", json=payload) as resp:
                    resp.raise_for_status()
                    for line in resp.iter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                                yield {
                                    "text": data.get("response", ""),
                                    "done": data.get("done", False),
                                }
                            except json.JSONDecodeError:
                                continue
        except Exception as e:
            logger.error(f"Ollama stream error: {e}")
            yield {"text": "", "error": str(e), "done": True}

    def _sleep_before_retry(self, attempt: int) -> None:
        base = settings.ollama_retry_base_delay_sec
        factor = settings.ollama_retry_backoff_factor
        jitter = settings.ollama_retry_jitter_sec
        delay = base * (factor ** max(0, attempt - 1))
        delay = delay + random.uniform(0, max(0.0, jitter))
        time.sleep(delay)

    @staticmethod
    def _is_retryable_status(status_code: int) -> bool:
        return status_code in set(settings.ollama_retryable_status_codes)


class LLMManager:
    def __init__(self) -> None:
        self.providers: list[LLMProvider] = []
        self._init_providers()

    def _init_providers(self) -> None:
        if settings.ollama_base_url:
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