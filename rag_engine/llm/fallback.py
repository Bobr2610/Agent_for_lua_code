import logging
from dataclasses import dataclass
from typing import Any

from rag_engine.config.settings import get_settings
from rag_engine.llm.llm_manager import LLMManager, LLMProvider

logger = logging.getLogger(__name__)


@dataclass
class FallbackConfig:
    provider: str
    model: str
    max_vram_gb: float = 0.0


class ModelFallbackManager:
    def __init__(self, llm_manager: LLMManager, fallback_chain: list[FallbackConfig] | None = None) -> None:
        cfg = get_settings()
        self.llm_manager = llm_manager
        self.fallback_chain = fallback_chain or [
            FallbackConfig(provider="ollama", model=cfg.OLLAMA_MODEL, max_vram_gb=8),
        ]

    def generate_with_fallback(self, prompt: str, **kwargs: Any) -> dict[str, Any]:
        errors: list[str] = []

        for config in self.fallback_chain:
            result = self.llm_manager.generate(prompt, provider=config.provider, model=config.model)
            if not result.get("error"):
                result["fallback_level"] = len(errors)
                return result

            errors.append(f"{config.provider}/{config.model}: {result.get('error', 'unknown')}")
            logger.warning(f"Fallback {config.provider}/{config.model} failed: {result.get('error')}")

        return {
            "text": "",
            "error": f"All fallbacks failed: {'; '.join(errors)}",
            "fallback_level": len(self.fallback_chain),
        }

    def generate_stream_with_fallback(self, prompt: str, **kwargs: Any):
        errors: list[str] = []

        for config in self.fallback_chain:
            try:
                yield from self.llm_manager.generate_stream(prompt, provider=config.provider, model=config.model)
                return
            except Exception as e:
                errors.append(f"{config.provider}/{config.model}: {str(e)}")
                logger.warning(f"Fallback stream {config.provider}/{config.model} failed: {e}")
                continue

        yield {"text": "", "error": f"All fallbacks failed: {'; '.join(errors)}", "done": True}


def create_fallback_manager(llm_manager: LLMManager) -> ModelFallbackManager:
    return ModelFallbackManager(llm_manager)