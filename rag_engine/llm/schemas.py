from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class TaskCategory(str, Enum):
    LAST_ELEMENT = "LAST_ELEMENT"
    COUNTER = "COUNTER"
    CLEANUP_VARS = "CLEANUP_VARS"
    ISO8601_CONVERT = "ISO8601_CONVERT"
    TYPE_CHECK = "TYPE_CHECK"
    ARRAY_FILTER = "ARRAY_FILTER"
    CODE_COMPLETION = "CODE_COMPLETION"
    TIME_CONVERT = "TIME_CONVERT"
    CUSTOM = "CUSTOM"


class SGRPlanResult(BaseModel):
    user_intent: str = Field(description="User intent in 10-100 words")
    category: TaskCategory = Field(description="Task category from enum")
    ambiguity_score: float = Field(ge=0.0, le=1.0, description="Ambiguity score 0.0-1.0")
    clarification_questions: list[str] = Field(default_factory=list, description="Questions for clarification")
    knowledge_base_queries: list[str] = Field(default_factory=list, description="Search queries for KB")
    action: Literal["PROCEED", "ASK_CLARIFICATION", "DECLINE"] = Field(description="Action to take")


class SRPResult(BaseModel):
    engineer_intervention_needed: bool = Field(description="Whether human engineer help is needed")
    issue_summary: str = Field(description="2-3 sentence summary")
    steps_completed: list[str] = Field(default_factory=list, description="Steps completed by agent")
    next_steps: list[str] = Field(default_factory=list, description="Recommended next steps")
    outcome: Literal["RESOLVED", "PARTIALLY_RESOLVED", "ESCALATION_REQUIRED", "FAILED"] = Field(
        description="Resolution outcome"
    )


class CodeGenerationResult(BaseModel):
    code: str = Field(description="Generated Lua code")
    language: str = Field(default="lua", description="Programming language")
    requires_clarification: bool = Field(default=False, description="Whether clarification was needed")
    validation_passed: bool | None = Field(default=None, description="Validation status")


class ValidationResult(BaseModel):
    passed: bool = Field(description="Validation passed")
    errors: list[str] = Field(default_factory=list, description="Validation errors")
    warnings: list[str] = Field(default_factory=list, description="Validation warnings")


class RefinementResult(BaseModel):
    refined_code: str = Field(description="Refined Lua code")
    iterations_used: int = Field(description="Number of refinement iterations")
    stop_reason: Literal["max_iterations", "validation_passed", "no_improvement"] = Field(
        description="Reason for stopping refinement"
    )
    validation_results: list[ValidationResult] = Field(default_factory=list, description="Validation results per iteration")