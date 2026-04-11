from pathlib import Path


class Retriever:
    def __init__(self) -> None:
        self.templates_dir = Path(__file__).resolve().parents[2] / "kb" / "templates"

    def top_k(self, prompt: str, k: int = 3) -> list[str]:
        if not self.templates_dir.exists():
            return []

        docs: list[tuple[int, str]] = []
        terms = {w.lower() for w in prompt.split()}

        for file in self.templates_dir.glob("*.lua"):
            text = file.read_text(encoding="utf-8")
            score = sum(1 for t in terms if t in text.lower())
            docs.append((score, text))

        docs.sort(key=lambda x: x[0], reverse=True)
        return [text for score, text in docs[:k] if score > 0] or [text for _, text in docs[:1]]
