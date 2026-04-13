import logging
from typing import Any

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

logger = logging.getLogger(__name__)


def compress_tool_messages(messages: list[Any], target_pct: float = 0.80) -> list[Any]:
    """Compress tool result messages proportionally based on relevance.
    
    Args:
        messages: List of messages to compress
        target_pct: Target percentage of original size (0.0-1.0)
    
    Returns:
        Compressed list of messages
    """
    if not messages:
        return []
    
    tool_messages = [m for m in messages if hasattr(m, "type") and m.type == "tool"]
    non_tool_messages = [m for m in messages if not (hasattr(m, "type") and m.type == "tool")]
    
    if not tool_messages:
        return messages
    
    total_size = sum(len(str(m.content)) for m in tool_messages)
    target_size = int(total_size * target_pct)
    
    sorted_tools = sorted(
        tool_messages,
        key=lambda m: _get_relevance_score(m),
        reverse=True,
    )
    
    compressed = []
    current_size = 0
    
    for msg in sorted_tools:
        msg_size = len(str(msg.content))
        if current_size + msg_size <= target_size or len(compressed) < 2:
            compressed.append(msg)
            current_size += msg_size
        else:
            remaining = target_size - current_size
            if remaining > 100:
                truncated = _truncate_message(msg, remaining)
                compressed.append(truncated)
                break
    
    compressed.sort(key=lambda m: messages.index(m))
    
    return non_tool_messages + compressed


def _get_relevance_score(message: Any) -> float:
    """Calculate relevance score for a tool message."""
    content = str(message.content).lower()
    
    score = 0.0
    
    if "error" not in content and "fail" not in content:
        score += 0.5
    
    if len(content) > 50:
        score += 0.3
    
    return score


def _truncate_message(message: Any, max_length: int) -> Any:
    """Truncate message content to max_length."""
    content = str(message.content)
    if len(content) <= max_length:
        return message
    
    truncated = content[:max_length] + "... [truncated]"
    
    if hasattr(message, "content"):
        message.content = truncated
    
    return message


def count_message_tokens(messages: list[Any]) -> int:
    """Count approximate tokens in messages."""
    return sum(len(str(m.content)) // 4 for m in messages)