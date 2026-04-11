from __future__ import annotations

import re


class LowCodePolicy:
    """Static checks specific to LowCode Lua restrictions."""

    JSONPATH_PATTERNS = [
        re.compile(r"\$\.", re.IGNORECASE),
        re.compile(r"\$\[", re.IGNORECASE),
        re.compile(r"jsonpath", re.IGNORECASE),
    ]

    def validate(self, code: str) -> list[str]:
        errors: list[str] = []
        for pattern in self.JSONPATH_PATTERNS:
            if pattern.search(code or ""):
                errors.append(
                    "LowCode policy violation: JsonPath is not allowed in Lua script; use direct field access."
                )
                break
        return errors
