from agent.config import settings


class ResponseFormatter:
    def format(
        self,
        *,
        session_id: str,
        code: str,
        status: str,
        questions: list[str],
        errors: list[str],
        iterations: int,
    ) -> dict:
        return {
            "session_id": session_id,
            "code": code,
            "status": status,
            "questions": questions,
            "errors": errors,
            "iterations": iterations,
            "model": settings.ollama_model,
        }
