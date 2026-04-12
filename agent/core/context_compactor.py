from __future__ import annotations

from agent.core.session_store import SessionState


class ContextCompactor:
    """Compacts long prompt history into a short deterministic summary block."""

    def __init__(self, *, max_chars: int, keep_recent: int) -> None:
        self.max_chars = max(500, max_chars)
        self.keep_recent = max(1, keep_recent)

    def maybe_compact(self, session: SessionState) -> dict:
        history = session.prompt_history
        if len(history) <= self.keep_recent:
            return {"compacted": False, "dropped": 0, "summary": ""}

        total_chars = sum(len(item) for item in history)
        if total_chars <= self.max_chars:
            return {"compacted": False, "dropped": 0, "summary": ""}

        old = history[: -self.keep_recent]
        recent = history[-self.keep_recent :]
        summary_lines = []
        for idx, prompt in enumerate(old, start=1):
            normalized = " ".join(prompt.split())
            summary_lines.append(f"{idx}. {normalized[:180]}")

        summary = "[COMPACTED_CONTEXT]\n" + "\n".join(summary_lines[:20])
        session.compacted_summaries.append(summary)
        session.compaction_count += 1

        session.prompt_history = [summary] + recent
        return {
            "compacted": True,
            "dropped": len(old),
            "summary": summary,
        }
