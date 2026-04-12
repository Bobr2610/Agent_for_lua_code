class RequestNormalizer:
    def normalize(self, prompt: str) -> str:
        return " ".join(prompt.strip().split())

    def detect_language(self, prompt: str) -> str:
        has_cyrillic = any("а" <= ch.lower() <= "я" for ch in prompt)
        return "ru" if has_cyrillic else "en"
