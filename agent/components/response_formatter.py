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
        syntax_ok: bool = True,
        static_ok: bool = True,
    ) -> dict:
        syntax_result = "ok" if syntax_ok else "error"
        static_result = "ok" if static_ok else ("warn" if not errors else "error")
        
        return {
            "session_id": session_id,
            "code": code,
            "status": status,
            "questions": questions,
            "errors": errors,
            "iterations": iterations,
            "model": settings.ollama_model,
            "validation": {
                "syntax": syntax_result,
                "static": static_result,
                "iterations": iterations,
            },
        }
