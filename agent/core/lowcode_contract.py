from __future__ import annotations

import json
import re
from typing import Any


class LowCodeContract:
    """Normalizes model output to LowCode JSON payload with lua{...}lua wrapper."""

    LUA_WRAPPER_RE = re.compile(r"lua\{(?P<code>[\s\S]*?)\}lua", re.IGNORECASE)
    FENCE_RE = re.compile(r"^```(?:lua|json)?\s*|\s*```$", re.IGNORECASE)

    def extract_lua_code(self, raw_text: str) -> tuple[str, str | None]:
        text = self._strip_fences((raw_text or "").strip())

        # Preferred format: JSON with lua{...}lua as value.
        json_payload = self._try_parse_json(text)
        if isinstance(json_payload, dict):
            nested = self._extract_lua_from_obj(json_payload)
            if nested is not None:
                return nested
            for key, value in json_payload.items():
                if isinstance(value, str):
                    wrapped = self._extract_from_wrapper(value)
                    if wrapped is not None:
                        normalized = self._normalize_wrapped_code(wrapped, key)
                        if normalized is not None:
                            return normalized
                        return wrapped.strip(), key

        # Fallback: raw wrapper in plain text.
        wrapped = self._extract_from_wrapper(text)
        if wrapped is not None:
            normalized = self._normalize_wrapped_code(wrapped, None)
            if normalized is not None:
                return normalized
            return wrapped.strip(), None

        # Fallback: plain Lua code.
        return text.strip(), None

    def build_lowcode_json_string(self, lua_code: str, key_name: str | None = None) -> str:
        key = (key_name or "result").strip() or "result"
        payload = {key: f"lua{{{lua_code.strip()}}}lua"}
        return json.dumps(payload, ensure_ascii=False)

    def _strip_fences(self, text: str) -> str:
        return self.FENCE_RE.sub("", text).strip()

    def _try_parse_json(self, text: str) -> dict[str, Any] | None:
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except Exception:
            return None
        return None

    def _extract_from_wrapper(self, text: str) -> str | None:
        m = self.LUA_WRAPPER_RE.search(text)
        if not m:
            return None
        return m.group("code")

    def _normalize_wrapped_code(self, wrapped: str, key_name: str | None) -> tuple[str, str | None] | None:
        # Some models return lua{{"key":{"lua":"..."}}}lua; recover inner Lua safely.
        obj = self._try_parse_json(wrapped.strip())
        if isinstance(obj, dict):
            nested = self._extract_lua_from_obj(obj)
            if nested is not None:
                code, nested_key = nested
                return code, nested_key or key_name
        return None

    def _extract_lua_from_obj(self, payload: dict[str, Any]) -> tuple[str, str | None] | None:
        direct = payload.get("lua")
        if isinstance(direct, str) and direct.strip():
            return direct.strip(), None

        for key, value in payload.items():
            if isinstance(value, dict):
                lua_value = value.get("lua")
                if isinstance(lua_value, str) and lua_value.strip():
                    return lua_value.strip(), str(key)
        return None

