from __future__ import annotations

import logging
from threading import Lock
from typing import Any

from agent.config import settings


logger = logging.getLogger(__name__)


class MemoryLayer:
    """Thin adapter around memlayer with graceful fallback when unavailable."""

    def __init__(self) -> None:
        self.enabled = settings.memory_enabled
        self.provider = settings.memory_provider.lower()
        self.model = settings.memory_model
        self.storage_path = settings.memory_storage_path
        self.user_id_prefix = settings.memory_user_id_prefix
        self.operation_mode = settings.memory_operation_mode
        self.provider_host = settings.memory_provider_host

        self._clients: dict[str, Any] = {}
        self._lock = Lock()
        self._import_error = ""

    def retrieve(self, *, session_id: str, prompt: str, max_items: int = 3) -> list[str]:
        if not self.enabled:
            return []

        client = self._get_client(session_id)
        if client is None:
            return []

        # Try known retrieval APIs across memlayer versions.
        retrieval_calls = [
            lambda: client.search_memories(prompt),
            lambda: client.search_memories(prompt, tier="balanced"),
            lambda: client.memory.search_service.search_memories(prompt),
        ]

        result: Any = None
        for call in retrieval_calls:
            try:
                result = call()
                break
            except Exception:
                continue

        return self._normalize_items(result, max_items=max_items)

    def remember_turn(self, *, session_id: str, user_prompt: str, generated_code: str, status: str) -> None:
        if not self.enabled:
            return

        client = self._get_client(session_id)
        if client is None:
            return

        text = (
            f"User task: {user_prompt}\n"
            f"Generation status: {status}\n"
            f"Generated Lua payload:\n{generated_code}"
        )

        try:
            if hasattr(client, "update_from_text"):
                client.update_from_text(text)
                return
        except Exception as err:
            logger.warning("memory_layer: update_from_text failed: %s", err)

    def get_runtime_config_errors(self) -> list[str]:
        if not self.enabled:
            return []
        errors: list[str] = []
        if self._import_error:
            errors.append(self._import_error)
        return errors

    def _get_client(self, session_id: str) -> Any | None:
        with self._lock:
            cached = self._clients.get(session_id)
            if cached is not None:
                return cached

            client = self._build_client(session_id)
            if client is None:
                return None

            self._clients[session_id] = client
            return client

    def _build_client(self, session_id: str) -> Any | None:
        try:
            from memlayer import Claude, Gemini, LMStudio, Ollama, OpenAI
        except Exception as err:
            self._import_error = f"memory_layer: memlayer import failed: {err}"
            logger.warning(self._import_error)
            return None

        provider_map = {
            "openai": OpenAI,
            "claude": Claude,
            "gemini": Gemini,
            "ollama": Ollama,
            "lmstudio": LMStudio,
        }

        provider_cls = provider_map.get(self.provider)
        if provider_cls is None:
            self._import_error = f"memory_layer: unsupported MEMORY_PROVIDER={self.provider!r}"
            logger.warning(self._import_error)
            return None

        kwargs: dict[str, Any] = {
            "model": self.model,
            "storage_path": self.storage_path,
            "user_id": f"{self.user_id_prefix}_{session_id}",
            "operation_mode": self.operation_mode,
        }

        if self.provider_host and self.provider in {"ollama", "lmstudio"}:
            kwargs["host"] = self.provider_host

        try:
            return provider_cls(**kwargs)
        except Exception as err:
            self._import_error = f"memory_layer: failed to initialize provider client: {err}"
            logger.warning(self._import_error)
            return None

    @staticmethod
    def _normalize_items(raw: Any, *, max_items: int) -> list[str]:
        if raw is None:
            return []

        if isinstance(raw, str):
            text = raw.strip()
            return [text] if text else []

        out: list[str] = []
        if isinstance(raw, dict):
            candidate = raw.get("text") or raw.get("content") or raw.get("memory")
            if isinstance(candidate, str) and candidate.strip():
                out.append(candidate.strip())
            return out[:max_items]

        if isinstance(raw, list):
            for item in raw:
                if len(out) >= max_items:
                    break
                if isinstance(item, str) and item.strip():
                    out.append(item.strip())
                    continue
                if isinstance(item, dict):
                    candidate = item.get("text") or item.get("content") or item.get("memory")
                    if isinstance(candidate, str) and candidate.strip():
                        out.append(candidate.strip())
            return out

        return []
