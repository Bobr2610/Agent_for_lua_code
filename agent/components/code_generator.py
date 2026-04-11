import httpx

from agent.config import settings


class CodeGenerator:
    def __init__(self) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model

    def generate(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_ctx": settings.ollama_num_ctx,
                "num_predict": settings.ollama_num_predict,
                "batch": 1,
                "parallel": 1,
            },
        }

        try:
            with httpx.Client(timeout=60) as client:
                resp = client.post(f"{self.base_url}/api/generate", json=payload)
                resp.raise_for_status()
                data = resp.json()
                return (data.get("response") or "").strip()
        except Exception:
            # Fallback keeps API usable for local development without Ollama.
            return "-- Ollama unavailable, fallback template\nfunction solve(input)\n  return input\nend"
