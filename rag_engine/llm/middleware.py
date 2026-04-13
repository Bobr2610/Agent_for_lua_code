import logging
from typing import Any, Callable

from rag_engine.config.settings import get_settings

logger = logging.getLogger(__name__)


def update_context_budget(state: dict[str, Any], runtime: Any) -> dict[str, Any]:
    """Middleware: Update context token budget before each model call."""
    from rag_engine.utils.context_tracker import get_current_context
    
    context = get_current_context()
    if context is None:
        return state
    
    settings = get_settings()
    context_window = settings.CONTEXT_WINDOW
    
    messages = state.get("messages", [])
    conversation_tokens = sum(len(str(m)) // 4 for m in messages)
    
    context.conversation_tokens = conversation_tokens
    
    tool_results = [m for m in messages if hasattr(m, "type") and m.type == "tool"]
    accumulated_tokens = sum(len(str(m.content)) // 4 for m in tool_results)
    context.accumulated_tool_tokens = accumulated_tokens
    
    return state


def compress_tool_results(state: dict[str, Any], runtime: Any) -> dict[str, Any]:
    """Middleware: Compress tool results when approaching context limit."""
    from rag_engine.llm.compression import compress_tool_messages
    
    settings = get_settings()
    threshold_pct = settings.LLM_COMPRESSION_THRESHOLD_PCT
    target_pct = settings.LLM_COMPRESSION_TARGET_PCT
    context_window = settings.CONTEXT_WINDOW
    
    messages = state.get("messages", [])
    if not messages:
        return state
    
    total_tokens = sum(len(str(m)) // 4 for m in messages)
    ratio = total_tokens / context_window if context_window > 0 else 0
    
    if ratio >= threshold_pct / 100:
        compressed = compress_tool_messages(messages, target_pct / 100)
        state["messages"] = compressed
        logger.info(f"Compressed tool results: {len(messages)} -> {len(compressed)} messages")
    
    return state


class SummarizationMiddleware:
    """Middleware: Compress conversation history when exceeding threshold."""
    
    def __init__(self) -> None:
        settings = get_settings()
        self.threshold_pct = settings.MEMORY_COMPRESSION_THRESHOLD_PCT
        self.messages_to_keep = settings.MEMORY_COMPRESSION_MESSAGES_TO_KEEP
        self.context_window = settings.CONTEXT_WINDOW
        self.max_tokens = int(self.context_window * (self.threshold_pct / 100))
    
    def should_summarize(self, messages: list[Any]) -> bool:
        total_tokens = sum(len(str(m)) // 4 for m in messages)
        return total_tokens > self.max_tokens
    
    async def summarize(self, messages: list[Any]) -> list[Any]:
        from rag_engine.llm.prompts import SUMMARIZATION_PROMPT
        from rag_engine.llm.llm_manager import get_llm_manager
        
        recent = messages[-self.messages_to_keep:]
        older = messages[:-self.messages_to_keep]
        
        if not older:
            return messages
        
        older_text = "\n".join([f"{m.type}: {m.content[:200]}" for m in older])
        prompt = SUMMARIZATION_PROMPT.format(messages=older_text)
        
        llm = get_llm_manager()
        result = await llm.generate(prompt)
        
        summary_msg = {"type": "system", "content": f"Summary: {result.get('text', '')}"}
        
        return [summary_msg] + recent


class ToolBudgetMiddleware:
    """Middleware: Update runtime context before each tool call."""
    
    async def before_tool(self, tool_name: str, tool_input: dict[str, Any], runtime: Any) -> None:
        from rag_engine.utils.context_tracker import get_current_context
        
        context = get_current_context()
        if context is None:
            context = runtime.context
        
        if context:
            settings = get_settings()
            context.conversation_tokens = 0
            context.accumulated_tool_tokens += len(str(tool_input)) // 4


def create_middleware_pipeline() -> list[Callable]:
    """Create middleware pipeline in correct execution order."""
    return [
        update_context_budget,
        compress_tool_results,
    ]