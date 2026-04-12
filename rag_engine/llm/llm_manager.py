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
        return {
            "num_ctx": settings.ollama_num_ctx,
            "num_predict": settings.ollama_num_predict,
            "batch": settings.ollama_batch,
            "parallel": settings.ollama_parallel,
        }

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
                                data = {"text": "", "done": False}
                                data = {"text": data.get("response", ""), "done": data.get("done", False)}
                            except Exception:
                                continue
                            yield data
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


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str | None = None, model: str = "gpt-4o-mini") -> None:
        self.api_key = api_key or settings.openai_api_key
        self.model = model

    @property
    def name(self) -> str:
        return "openai"

    def generate(self, prompt: str, **kwargs: Any) -> dict:
        if not self.api_key:
            return {"text": "", "provider": self.name, "model": self.model, "error": "No API key"}

        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={"model": self.model, "messages": [{"role": "user", "content": prompt}], "stream": False},
                )
                resp.raise_for_status()
                data = resp.json()
                return {"text": data["choices"][0]["message"]["content"], "provider": self.name, "model": self.model}
        except Exception as e:
            return {"text": "", "provider": self.name, "model": self.model, "error": str(e)}

    def generate_stream(self, prompt: str, **kwargs: Any) -> Iterator[dict]:
        if not self.api_key:
            yield {"text": "", "error": "No API key", "done": True}
            return

        try:
            with httpx.Client(timeout=60.0) as client:
                with client.stream(
                    "POST",
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={"model": self.model, "messages": [{"role": "user", "content": prompt}], "stream": True},
                ) as resp:
                    resp.raise_for_status()
                    for line in resp.iter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str == "[DONE]":
                                yield {"text": "", "done": True}
                                return
                            try:
                                import json

                                data = json.loads(data_str)
                                content = data["choices"][0].get("delta", {}).get("content", "")
                                yield {"text": content, "done": False}
                            except Exception:
                                continue
        except Exception as e:
            yield {"text": "", "error": str(e), "done": True}


class LLMManager:
    def __init__(self) -> None:
        self.providers: list[LLMProvider] = []
        self._init_providers()

    def _init_providers(self) -> None:
        if settings.ollama_base_url:
            self.providers.append(OllamaProvider())
            logger.info("Initialized Ollama provider")

        if settings.openai_api_key:
            self.providers.append(OpenAIProvider(model=settings.openai_model or "gpt-4o-mini"))
            logger.info("Initialized OpenAI provider")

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
            yield from p.generate_stream(prompt, **kwargs)
            return

        yield {"text": "", "error": "No providers available", "done": True}


_llm_manager_instance: LLMManager | None = None


def get_llm_manager() -> LLMManager:
    """Get or create LLM manager singleton."""
    global _llm_manager_instance
    if _llm_manager_instance is None:
        _llm_manager_instance = LLMManager()
    return _llm_manager_instance