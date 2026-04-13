import asyncio
import json
import logging
from typing import Any, AsyncGenerator

from rag_engine.llm.llm_manager import get_llm_manager
from rag_engine.utils.context_tracker import set_current_context, AgentContext

logger = logging.getLogger(__name__)


async def generate_chat_response(
    message: str,
    history: list[dict[str, Any]],
    session_id: str = "default",
) -> AsyncGenerator[str, None]:
    """Generate streaming chat response."""
    
    context = AgentContext(session_id=session_id)
    set_current_context(context)
    
    llm = get_llm_manager()
    
    system_prompt = """Ты — AI-агент для генерации Lua-скриптов в LowCode среде.
    
Используй инструменты для анализа запроса и поиска примеров.
Сгенерируй Lua код и верни его в формате: {"result":"lua{код}lua"}"""
    
    history_text = "\n".join([f"User: {h['user']}\nAssistant: {h.get('assistant', '')}" for h in history])
    
    full_prompt = f"""{system_prompt}

История:
{history_text}

Запрос: {message}

Проанализируй запрос, найди релевантные примеры, сгенерируй и валидируй код.
Верни только JSON с результатом."""
    
    try:
        async for chunk in llm.generate_stream(full_prompt):
            try:
                data = json.loads(chunk) if chunk.startswith("{") else {"text": chunk}
                yield f"data: {json.dumps(data)}\n\n"
            except json.JSONDecodeError:
                yield f"data: {json.dumps({'text': chunk})}\n\n"
    except Exception as e:
        logger.error(f"Chat generation failed: {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
    finally:
        set_current_context(None)


async def process_agent_step(
    agent_executor: Any,
    input_dict: dict[str, Any],
) -> AsyncGenerator[dict[str, Any], None]:
    """Process a single agent step and yield events."""
    
    yield {"type": "thinking", "content": "Analyzing request..."}
    
    context = get_current_context()
    if context:
        yield {"type": "sgr_planning", "sgr_plan": context.sgr_plan.dict() if context.sgr_plan else None}
    
    yield {"type": "thinking", "content": "Retrieving context..."}
    
    try:
        result = await agent_executor.ainvoke(input_dict)
        
        yield {"type": "response", "content": result.get("output", "")}
        
    except Exception as e:
        logger.error(f"Agent execution failed: {e}")
        yield {"type": "error", "content": str(e)}


def format_sgr_response(sgr_plan: dict[str, Any]) -> dict[str, Any]:
    """Format SGR planning response for UI."""
    return {
        "ui_type": "sgr_planning",
        "user_intent": sgr_plan.get("user_intent", ""),
        "category": sgr_plan.get("category", ""),
        "ambiguity_score": sgr_plan.get("ambiguity_score", 0),
    }


def format_search_bubble(query: str, results_count: int) -> dict[str, Any]:
    """Format search bubble for UI."""
    return {
        "ui_type": "search_bubble",
        "query": query,
        "results_count": results_count,
        "status": "pending",
    }


def format_completion_message(answer: str, articles: list[dict]) -> dict[str, Any]:
    """Format final completion message."""
    return {
        "ui_type": "completion",
        "answer": answer,
        "articles": articles,
        "diagnostics": {
            "articles_retrieved": len(articles),
            "queries_executed": 1,
        },
    }