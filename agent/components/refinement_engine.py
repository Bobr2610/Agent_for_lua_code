from agent.components.code_generator import CodeGenerator
from agent.components.prompt_builder import PromptBuilder


class RefinementEngine:
    def __init__(self, generator: CodeGenerator, prompt_builder: PromptBuilder) -> None:
        self.generator = generator
        self.prompt_builder = prompt_builder

    def refine(self, code: str, errors: list[str]) -> str:
        prompt = self.prompt_builder.build_refine_prompt(code=code, errors=errors)
        return self.generator.generate(prompt)
