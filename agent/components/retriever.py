from pathlib import Path
import re


class Retriever:
    _TOKEN_RE = re.compile(r"[a-zA-Zа-яА-Я0-9_]+")

    _SYNONYMS = {
        "последний": {"last", "latest", "tail"},
        "email": {"emails", "mail"},
        "счетчик": {"counter", "count", "try_count_n", "попыток", "attempt"},
        "очисти": {"cleanup", "remove", "filter", "очистка"},
        "время": {"time", "datum", "iso", "unix", "timestamp"},
        "iso": {"iso8601", "time", "datum"},
        "unix": {"epoch", "timestamp", "recalltime"},
        "массив": {"array", "items", "list"},
        "фильтрация": {"filter", "discount", "markdown"},
        "квадрат": {"square", "squared", "pow"},
    }

    def __init__(self) -> None:
        self.templates_dir = Path(__file__).resolve().parents[2] / "kb" / "templates"

    def top_k(self, prompt: str, k: int = 3) -> list[str]:
        scored = self.top_k_with_scores(prompt, k)
        return [item["text"] for item in scored]

    def top_k_with_scores(self, prompt: str, k: int = 3) -> list[dict]:
        if not self.templates_dir.exists():
            return []

        docs: list[tuple[float, str, str]] = []
        terms = self._expand_terms(self._tokenize(prompt))

        for file in self.templates_dir.glob("*.lua"):
            text = file.read_text(encoding="utf-8")
            score = self._score_doc(file.stem, text, terms)
            docs.append((score, text, file.name))

        docs.sort(key=lambda x: x[0], reverse=True)
        ranked = [
            {"name": name, "score": round(score, 3), "text": text}
            for score, text, name in docs[: max(1, k)]
            if score > 0
        ]
        if ranked:
            return ranked
        if not docs:
            return []
        top_score, top_text, top_name = docs[0]
        return [{"name": top_name, "score": round(top_score, 3), "text": top_text}]

    def _score_doc(self, stem: str, text: str, terms: set[str]) -> float:
        if not terms:
            return 0.0

        stem_tokens = self._tokenize(stem.replace("_", " "))
        text_tokens = self._tokenize(text)
        text_blob = " ".join(text_tokens)

        score = 0.0
        for term in terms:
            if term in stem_tokens:
                score += 2.5
            if term in text_tokens:
                score += 1.25
            elif term in text_blob:
                score += 0.5

        # Small boost for concise and focused templates when score ties.
        score += min(0.5, 200.0 / max(200.0, float(len(text))))
        return score

    def _tokenize(self, text: str) -> set[str]:
        raw = {t.lower() for t in self._TOKEN_RE.findall(text or "")}
        normalized: set[str] = set()
        for token in raw:
            if len(token) < 2:
                continue
            normalized.add(token)
            stemmed = self._stem(token)
            if stemmed != token:
                normalized.add(stemmed)
        return normalized

    def _expand_terms(self, terms: set[str]) -> set[str]:
        expanded = set(terms)
        for term in list(terms):
            if term in self._SYNONYMS:
                expanded.update(self._SYNONYMS[term])
        return expanded

    @staticmethod
    def _stem(token: str) -> str:
        ru_suffixes = ("ами", "ями", "ого", "ему", "ому", "иях", "иях", "ия", "ие", "ий", "ой", "ая", "ое", "ые", "ов", "ев", "ам", "ям", "ах", "ях", "ом", "ем", "а", "я", "ы", "и", "е", "у", "ю")
        en_suffixes = ("ing", "ed", "es", "s")

        if len(token) > 5:
            for suffix in ru_suffixes:
                if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                    return token[: -len(suffix)]
        if len(token) > 4:
            for suffix in en_suffixes:
                if token.endswith(suffix) and len(token) - len(suffix) >= 3:
                    return token[: -len(suffix)]
        return token
