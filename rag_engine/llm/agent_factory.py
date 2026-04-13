import logging

logger = logging.getLogger(__name__)


def create_rag_agent(**kwargs):
    """Create a basic RAG agent - delegates to AgentOrchestrator."""
    from agent.core.orchestrator import AgentOrchestrator
    return AgentOrchestrator()