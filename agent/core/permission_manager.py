from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PermissionDecision:
    action: str
    role: str
    decision: str
    reason: str = ""


class PermissionManager:
    """Evaluates allow/deny/ask decisions for internal agent actions."""

    def __init__(self) -> None:
        self._rules: dict[str, dict[str, str]] = {
            "explorer": {
                "task.explore": "allow",
                "task.generate": "deny",
                "task.validate": "deny",
                "session.compact": "allow",
            },
            "generator": {
                "task.explore": "allow",
                "task.generate": "allow",
                "task.validate": "allow",
                "session.compact": "allow",
            },
            "validator": {
                "task.explore": "allow",
                "task.generate": "deny",
                "task.validate": "allow",
                "session.compact": "allow",
            },
            "orchestrator": {
                "task.explore": "allow",
                "task.generate": "allow",
                "task.validate": "allow",
                "session.compact": "ask",
            },
        }

    def evaluate(self, *, role: str, action: str, replies: dict[str, str] | None = None) -> PermissionDecision:
        normalized_replies = self._normalize_replies(replies)
        if action in normalized_replies:
            user_decision = normalized_replies[action]
            return PermissionDecision(action=action, role=role, decision=user_decision, reason="user_reply")

        role_rules = self._rules.get(role, {})
        decision = role_rules.get(action, "ask")
        return PermissionDecision(action=action, role=role, decision=decision, reason="policy")

    @staticmethod
    def _normalize_replies(replies: dict[str, str] | None) -> dict[str, str]:
        if not replies:
            return {}

        out: dict[str, str] = {}
        for action, value in replies.items():
            decision = (value or "").strip().lower()
            if decision not in {"allow", "deny"}:
                continue
            out[action] = decision
        return out
