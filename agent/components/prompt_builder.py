from pathlib import Path


class PromptBuilder:
    def __init__(self) -> None:
        prompts_dir = Path(__file__).resolve().parents[1] / "prompts"
        self.system_prompt = (prompts_dir / "system_lua_ru_en.txt").read_text(encoding="utf-8")
        self.refine_prompt = (prompts_dir / "refine_from_errors.txt").read_text(encoding="utf-8")

    def build_generation_prompt(
        self,
        user_prompt: str,
        language: str,
        examples: list[str],
        answers: dict[str, str],
        memory_hints: list[str],
    ) -> str:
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
