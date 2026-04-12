from agent.core.config import settings


class ResponseFormatter:
    def format(
        self,
        *,
        session_id: str,
        code: str,
        status: str,
        questions: list[str],
        permission_requests: list[str],
        errors: list[str],
        iterations: int,
        syntax_ok: bool = True,
        static_ok: bool = True,
        generation_source: str = "model",
        generation_attempts: int = 1,
        generation_error: str = "",
        latency_ms: int = 0,
        refine_stop_reason: str = "none",
        retrieval_top_scores: list[dict] | None = None,
        retriever_config_errors: list[str] | None = None,
        runtime_config_errors: list[str] | None = None,
    ) -> dict:
        syntax_result = "ok" if syntax_ok else "error"
        static_result = "ok" if static_ok else ("warn" if not errors else "error")
        
        return {
            "session_id": session_id,
            "code": code,
            "status": status,
            "questions": questions,
            "permission_requests": permission_requests,
            "errors": errors,
            "iterations": iterations,
            "model": settings.ollama_model,
            "generation": {
                "source": generation_source,
                "attempts": generation_attempts,
                "used_fallback": generation_source != "model",
                "fallback_reason": generation_error,
            },
            "runtime": {
                "latency_ms": latency_ms,
                "refine_stop_reason": refine_stop_reason,
                "retrieval_top_scores": retrieval_top_scores or [],
                "retriever_config_errors": retriever_config_errors or [],
                "runtime_config_errors": runtime_config_errors or [],
            },
            "validation": {
                "syntax": syntax_result,
                "static": static_result,
                "iterations": iterations,
            },
        }
