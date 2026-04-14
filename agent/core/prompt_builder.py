from pathlib import Path
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class PromptBuilder:
    def __init__(self) -> None:
        prompts_dir = Path(__file__).resolve().parent / "prompts"
        system_file = prompts_dir / "system_lua_ru_en.txt"
        refine_file = prompts_dir / "refine_from_errors.txt"

        self.system_prompt = ""
        self.refine_prompt = ""

        if system_file.exists():
            self.system_prompt = system_file.read_text(encoding="utf-8")
        else:
            logger.warning(f"Prompt file not found: {system_file}")

        if refine_file.exists():
            self.refine_prompt = refine_file.read_text(encoding="utf-8")
        else:
            logger.warning(f"Prompt file not found: {refine_file}")

    def build_generation_prompt(
        self,
        user_prompt: str,
        language: str,
        examples: list[str],
        answers: dict[str, str],
        memory_hints: Optional[list[str]] = None,
    ) -> str:
        memory_hints = memory_hints or []
        examples_block = "\n\n".join(f"Example #{i + 1}:\n{ex}" for i, ex in enumerate(examples))
        answers_block = "\n".join(f"- {k}: {v}" for k, v in answers.items())
        memory_block = "\n".join(f"- {item}" for item in memory_hints)

        return (
            f"{self.system_prompt}\n"
            f"Language: {language}\n"
            f"User task: {user_prompt}\n"
            f"Clarifications:\n{answers_block or '- none'}\n"
            f"Memory context:\n{memory_block or '- none'}\n"
            f"Reference examples:\n{examples_block or '- none'}\n"
            "Generate final Lua code now."
        )

    def build_refine_prompt(self, code: str, errors: list[str]) -> str:
        errors_block = "\n".join(f"- {e}" for e in errors)
        return (
            f"{self.refine_prompt}\n"
            f"Current code:\n{code}\n"
            f"Errors:\n{errors_block}\n"
        )
