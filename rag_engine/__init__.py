"""LocalScript RAG Engine - Server-side AI agent for Lua code generation."""

from rag_engine.config.settings import get_settings

__version__ = get_settings().APP_VERSION

__all__ = [
    "get_settings",
]