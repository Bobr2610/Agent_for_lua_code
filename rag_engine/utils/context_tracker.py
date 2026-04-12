from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class TaskCategory(str, Enum):
    CODE_GENERATION = "CODE_GENERATION"
    CODE_COMPLETION = "CODE_COMPLETION"
    DATA_TRANSFORM = "DATA_TRANSFORM"
    TIME_CONVERT = "TIME_CONVERT"
    ARRAY_FILTER = "ARRAY_FILTER"
    VALIDATION = "VALIDATION"
    CUSTOM = "CUSTOM"


class ActionType(str, Enum):
    PROCEED = "PROCEED"
    ASK_CLARIFICATION = "ASK_CLARIFICATION"
    DECLINE = "DECLINE"


class SGRPlanResult(BaseModel):
    user_intent: str = Field(description="User intent description")
    category: TaskCategory = Field(description="Task category")
    ambiguity_score: float = Field(ge=0.0, le=1.0, description="Ambiguity score")
    clarification_questions: list[str] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
    action: ActionType = Field(description="Action to take")


class AgentContext(BaseModel, populate_by_name=True):
    session_id: str = ""
    sgr_plan: SGRPlanResult | None = Field(default=None, exclude=True)
    query_traces: list[dict[str, Any]] = Field(default_factory=list, exclude=True)
    conversation_tokens: int = 0
    accumulated_tool_tokens: int = 0
    fetched_kb_ids: set[str] = Field(default_factory=set, exclude=True)
    final_articles: list[dict[str, Any]] = Field(default_factory=list, exclude=True)
    final_answer: str = Field(default="", exclude=True)
    pending_ui_messages: list[dict[str, Any]] = Field(default_factory=list, exclude=True)
    emitted_ui_ids: set[str] = Field(default_factory=set, exclude=True)
    diagnostics: dict[str, Any] = Field(default_factory=dict, exclude=True)


class QueryTrace(BaseModel):
    query: str
    confidence: float
    articles: list[dict[str, Any]]
    chunks: int


_current_context: "AgentContext | None" = None


def set_current_context(context: AgentContext | None) -> None:
    global _current_context
    _current_context = context


def get_current_context() -> AgentContext | None:
    return _current_context