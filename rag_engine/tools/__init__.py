from langchain_core.tools import tool
import json
import re
from typing import Any

from rag_engine.llm.llm_manager import get_llm_manager
from rag_engine.llm.prompts import SGR_SYSTEM_PROMPT
from rag_engine.utils.context_tracker import get_current_context, set_current_context, AgentContext, SGRPlanResult, TaskCategory, ActionType


def analyse_user_request(user_prompt: str, context: str = "") -> dict[str, Any]:
    """SGR Planning: Analyze user request and create execution plan.
    
    Use this tool first to understand what the user wants and determine
    the appropriate category and action plan.
    """
    ctx = get_current_context()
    if ctx is None:
        ctx = AgentContext(session_id="default")
        set_current_context(ctx)
    
    llm = get_llm_manager()
    
    prompt = f"""Проанализируй запрос и верни JSON:

Запрос: {user_prompt}
Контекст: {context}

Верни структурированный анализ в формате JSON с полями:
- user_intent: описание намерения
- category: одна из CODE_GENERATION, CODE_COMPLETION, DATA_TRANSFORM, TIME_CONVERT, ARRAY_FILTER, VALIDATION, CUSTOM
- ambiguity_score: число от 0 до 1
- clarification_questions: список вопросов для уточнения
- search_queries: список поисковых запросов
- action: PROCEED, ASK_CLARIFICATION или DECLINE"""

    import asyncio
    result = asyncio.run(llm.generate(f"{SGR_SYSTEM_PROMPT}\n\n{prompt}"))
    
    if result.get("error"):
        return {"error": result["error"]}
    
    try:
        json_match = re.search(r'\{.*\}', result["text"], re.DOTALL)
        if json_match:
            data = json.loads(json_match.group())
            sgr_plan = SGRPlanResult(
                user_intent=data.get("user_intent", user_prompt),
                category=TaskCategory(data.get("category", "CUSTOM")),
                ambiguity_score=float(data.get("ambiguity_score", 0.5)),
                clarification_questions=data.get("clarification_questions", []),
                search_queries=data.get("search_queries", [user_prompt]),
                action=ActionType(data.get("action", "PROCEED")),
            )
            ctx.sgr_plan = sgr_plan
            set_current_context(ctx)
            return {
                "user_intent": sgr_plan.user_intent,
                "category": sgr_plan.category.value,
                "ambiguity_score": sgr_plan.ambiguity_score,
                "clarification_questions": sgr_plan.clarification_questions,
                "search_queries": sgr_plan.search_queries,
                "action": sgr_plan.action.value,
            }
    except Exception as e:
        return {"error": f"Failed to parse SGR result: {e}"}
    
    return {"error": "Failed to analyze request"}


def retrieve_context(query: str, top_k: int = 5) -> dict[str, Any]:
    """RAG Retrieval: Search the knowledge base for relevant Lua code examples.
    
    Use this tool to find relevant code examples from the knowledge base
    before generating new code.
    """
    import asyncio
    
    from rag_engine.retrieval.retriever import get_retriever
    
    retriever = get_retriever()
    
    async def fetch():
        return await retriever.retrieve(query, top_k=top_k)
    
    results = asyncio.run(fetch())
    
    ctx = get_current_context()
    if ctx:
        ctx.query_traces.append({
            "query": query,
            "confidence": results[0].get("score", 0) if results else 0,
            "articles": results,
        })
        for r in results:
            ctx.fetched_kb_ids.add(r.get("id", ""))
        ctx.final_articles.extend(results)
    
    return {
        "query": query,
        "results": results,
        "count": len(results),
    }


def validate_lua_code(lua_code: str, context: str = "") -> dict[str, Any]:
    """Validate Lua code syntax and LowCode API compliance.
    
    Use this tool to validate generated code before returning to user.
    """
    errors = []
    warnings = []
    
    if "JsonPath" in lua_code or "${" in lua_code:
        warnings.append("Using JsonPath is not allowed in LowCode")
    
    if "wf.vars" not in lua_code and "wf.initVariables" not in lua_code:
        warnings.append("Code should use wf.vars or wf.initVariables")
    
    basic_checks = [
        (r"end\s*end\s*end", "Too many 'end' statements"),
        (r"then\s*then", "Duplicate 'then'"),
        (r"do\s*do", "Duplicate 'do'"),
    ]
    
    for pattern, msg in basic_checks:
        if re.search(pattern, lua_code):
            errors.append(msg)
    
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


TOOL_REGISTRY = {
    "analyse_user_request": analyse_user_request,
    "retrieve_context": retrieve_context,
    "validate_lua_code": validate_lua_code,
}