from rag_engine.validator.runners.run_luac import run_luac
from rag_engine.validator.runners.run_luacheck import run_luacheck


class ValidatorService:
    def validate(self, code: str) -> dict:
        errors: list[str] = []

        ok_luac, err_luac = run_luac(code)
        if not ok_luac:
            errors.extend(err_luac)

        ok_luacheck, err_luacheck = run_luacheck(code)
        if not ok_luacheck:
            errors.extend(err_luacheck)

        return {"ok": len(errors) == 0, "errors": errors}
