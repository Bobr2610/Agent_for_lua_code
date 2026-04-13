from validator.validator_service import ValidatorService
from agent.core.lowcode_policy import LowCodePolicy


class ValidationOrchestrator:
    def __init__(self) -> None:
        self.validator = ValidatorService()
        self.policy = LowCodePolicy()

    def validate(self, code: str) -> tuple[bool, list[str]]:
        result = self.validator.validate(code)
        policy_errors = self.policy.validate(code)
        errors = result.get("errors", []) + policy_errors
        return len(errors) == 0, errors

    def validate_full(self, code: str) -> tuple[bool, bool, list[str]]:
        result = self.validator.validate(code)
        errors = result.get("errors", []) + self.policy.validate(code)
        syntax_ok = len(errors) == 0
        static_ok = len(errors) == 0 or all("warning" in e.lower() or "warn" in e.lower() for e in errors)
        return syntax_ok, static_ok, errors
