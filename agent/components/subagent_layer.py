from __future__ import annotations

from agent.components.code_generator import CodeGenerator
from agent.components.lowcode_contract import LowCodeContract
from agent.components.prompt_builder import PromptBuilder
from agent.components.retriever import Retriever
from agent.components.validation_orchestrator import ValidationOrchestrator


class SubagentLayer:
    """Role-separated execution units similar to planner/explorer/coder/validator flow."""

    def __init__(
        self,
        *,
        retriever: Retriever,
        prompt_builder: PromptBuilder,
        generator: CodeGenerator,
        validator: ValidationOrchestrator,
        contract: LowCodeContract,
    ) -> None:
        self.retriever = retriever
        self.prompt_builder = prompt_builder
        self.generator = generator
        self.validator = validator
        self.contract = contract

    def explorer(self, *, prompt: str, top_k: int) -> dict:
        retrieval_items = self.retriever.top_k_with_scores(prompt, top_k)
        examples = [item["text"] for item in retrieval_items]
        scores = [{"name": item.get("name", ""), "score": item.get("score", 0.0)} for item in retrieval_items]
        return {
            "examples": examples,
            "scores": scores,
            "config_errors": self.retriever.get_runtime_config_errors(),
        }

    def generator_agent(
        self,
        *,
        prompt: str,
        language: str,
        examples: list[str],
        answers: dict[str, str],
        memory_hints: list[str],
    ) -> dict:
        gen_prompt = self.prompt_builder.build_generation_prompt(
            user_prompt=prompt,
            language=language,
            examples=examples,
            answers=answers,
            memory_hints=memory_hints,
        )
        generation = self.generator.generate_with_meta(gen_prompt)
        code, key_name = self.contract.extract_lua_code(generation.get("text", ""))
        return {
            "code": code,
            "key_name": key_name,
            "generation": generation,
        }

    def validator_agent(self, *, code: str) -> dict:
        syntax_ok, static_ok, errors = self.validator.validate_full(code)
        return {
            "syntax_ok": syntax_ok,
            "static_ok": static_ok,
            "errors": errors,
        }
