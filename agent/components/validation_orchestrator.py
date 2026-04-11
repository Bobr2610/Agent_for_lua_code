from validator.validator_service import ValidatorService


class ValidationOrchestrator:
    def __init__(self) -> None:
        self.validator = ValidatorService()

    def validate(self, code: str) -> tuple[bool, list[str]]:
        result = self.validator.validate(code)
        return result["ok"], result["errors"]
