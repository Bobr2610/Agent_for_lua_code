import logging
import threading
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class AgentContext:
    session_id: str
    tokens_used: int = 0
    tokens_budget: int = 4096
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def budget_ratio(self) -> float:
        if self.tokens_budget == 0:
            return 0.0
        return self.tokens_used / self.tokens_budget

    def add_tokens(self, count: int) -> None:
        self.tokens_used += count

    def add_tool_call(self, tool_name: str, result: Any) -> None:
        self.tool_calls.append({"tool": tool_name, "result": result})

    def should_fallback(self) -> bool:
        return self.budget_ratio >= 0.9

    def should_compress_tool_results(self) -> bool:
        return self.budget_ratio >= 0.85

    def should_summarize_memory(self) -> bool:
        return self.budget_ratio >= 0.8


class ContextTracker:
    _local = threading.local()

    @classmethod
    def set_context(cls, context: AgentContext) -> None:
        cls._local.context = context

    @classmethod
    def get_context(cls) -> AgentContext | None:
        return getattr(cls._local, "context", None)

    @classmethod
    def clear_context(cls) -> None:
        if hasattr(cls._local, "context"):
            del cls._local.context


class ContextBudgetManager:
    PRE_AGENT_THRESHOLD = 0.9
    TOOL_RESULTS_THRESHOLD = 0.85
    MEMORY_THRESHOLD = 0.8

    def __init__(self, budget: int = 4096) -> None:
        self.budget = budget

    def check_budget(self, context: AgentContext) -> dict[str, Any]:
        ratio = context.budget_ratio

        if ratio >= self.PRE_AGENT_THRESHOLD:
            return {
                "action": "fallback",
                "reason": "Pre-agent budget exhausted",
                "ratio": ratio,
            }

        if ratio >= self.TOOL_RESULTS_THRESHOLD:
            return {
                "action": "compress_tool_results",
                "reason": "Tool results budget exhausted",
                "ratio": ratio,
            }

        if ratio >= self.MEMORY_THRESHOLD:
            return {
                "action": "summarize_memory",
                "reason": "Memory budget exhausted",
                "ratio": ratio,
            }

        return {"action": "proceed", "reason": "Budget OK", "ratio": ratio}

    def compress_tool_results(self, results: list[dict[str, Any]], max_size: int = 2000) -> list[dict[str, Any]]:
        if not results:
            return results

        total_size = sum(len(str(r)) for r in results)
        if total_size <= max_size:
            return results

        compressed = []
        for r in results:
            compressed_r = dict(r)
            if "result" in compressed_r and isinstance(compressed_r["result"], str):
                if len(compressed_r["result"]) > 500:
                    compressed_r["result"] = compressed_r["result"][:500] + "... [truncated]"
            compressed.append(compressed_r)

        return compressed


def create_context(session_id: str, budget: int = 4096) -> AgentContext:
    context = AgentContext(session_id=session_id, tokens_budget=budget)
    ContextTracker.set_context(context)
    return context


def get_current_context() -> AgentContext | None:
    return ContextTracker.get_context()