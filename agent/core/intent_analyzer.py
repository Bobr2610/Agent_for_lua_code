class IntentAndAmbiguityAnalyzer:
    def analyze(self, prompt: str) -> dict:
        words = prompt.split()
        unclear = len(words) < 5 or ("скрипт" in prompt.lower() and len(words) < 8)
        if unclear:
            return {
                "need_clarification": True,
                "questions": [
                    "Какой вход ожидается у функции/скрипта?",
                    "Какой формат результата нужен?",
                ],
            }
        return {"need_clarification": False, "questions": []}
