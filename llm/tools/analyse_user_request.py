import json
import logging
import re
from typing import Any

from llm.llm_manager import LLMManager
from llm.prompts import SGR_SYSTEM_PROMPT, SGR_USER_PROMPT
from llm.schemas import SGRPlanResult, TaskCategory

logger = logging.getLogger(__name__)


class AnalyseUserRequestTool:
    def __init__(self, llm_manager: LLMManager) -> None:
        self.llm = llm_manager

    def execute(self, user_prompt: str, context: str = "") -> SGRPlanResult:
        prompt = SGR_USER_PROMPT.format(user_prompt=user_prompt, context=context or "Контекст не предоставлен")

        result = self.llm.generate(
            prompt=f"{SGR_SYSTEM_PROMPT}\n\n{prompt}",
        )

        if result.get("error"):
            logger.warning(f"SGR analysis failed: {result['error']}")
            return self._fallback_result(user_prompt)

        return self._parse_result(result["text"], user_prompt)

    def _fallback_result(self, user_prompt: str) -> SGRPlanResult:
        return SGRPlanResult(
            user_intent=user_prompt[:100],
            category=TaskCategory.CUSTOM,
            ambiguity_score=0.5,
            clarification_questions=[],
            knowledge_base_queries=[user_prompt],
            action="PROCEED",
        )

    def _parse_result(self, response: str, user_prompt: str) -> SGRPlanResult:
        json_match = re.search(r"\{.*\}", response, re.DOTALL)
        if not json_match:
            return self._fallback_result(user_prompt)

        try:
            data = json.loads(json_match.group())
            return SGRPlanResult(
                user_intent=data.get("user_intent", user_prompt[:100]),
                category=TaskCategory(data.get("category", "CUSTOM")),
                ambiguity_score=float(data.get("ambiguity_score", 0.5)),
                clarification_questions=data.get("clarification_questions", []),
                knowledge_base_queries=data.get("knowledge_base_queries", [user_prompt]),
                action=data.get("action", "PROCEED"),
            )
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse SGR result: {e}")
            return self._fallback_result(user_prompt)


def create_analyse_user_request_tool() -> AnalyseUserRequestTool:
    return AnalyseUserRequestTool(LLMManager())