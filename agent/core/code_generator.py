import random
import time
import json
from collections.abc import Iterator

import httpx

from agent.core.config import settings


class CodeGenerator:
    def __init__(self) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model

    def generate(self, prompt: str) -> str:
        result = self.generate_with_meta(prompt)
        return result.get("text", "")

    def stream_generate(self, prompt: str) -> Iterator[str]:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "num_ctx": settings.ollama_num_ctx,
                "num_predict": settings.ollama_num_predict,
                "batch": settings.ollama_batch,
                "parallel": settings.ollama_parallel,
                "num_threads": settings.ollama_num_threads or None,
                "num_gpu": settings.ollama_num_gpu_layers or None,
            },
        }
        try:
            with httpx.Client(timeout=settings.ollama_timeout_sec) as client:
                with client.stream("POST", f"{self.base_url}/api/generate", json=payload) as resp:
                    resp.raise_for_status()
                    for line in resp.iter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                            except Exception:
                                continue
                            chunk = data.get("response", "") if isinstance(data, dict) else ""
                            if chunk:
                                yield chunk
        except Exception as e:
            yield f"-- Error streaming: {e}\n"

    def generate_with_meta(self, prompt: str) -> dict:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_ctx": settings.ollama_num_ctx,
                "num_predict": settings.ollama_num_predict,
                "batch": settings.ollama_batch,
                "parallel": settings.ollama_parallel,
                "num_threads": settings.ollama_num_threads or None,
                "num_gpu": settings.ollama_num_gpu_layers or None,
            },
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
                        "source": "model",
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

        # Fallback keeps API usable for local development without Ollama.
        return {
            "text": "-- Ollama unavailable, fallback template\nfunction solve(input)\n  return input\nend",
            "source": "fallback",
            "attempts": attempts,
            "error": last_error,
        }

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
