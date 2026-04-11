from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, description="Текст задачи на естественном языке")
    session_id: str | None = Field(default=None)
    clarification_answers: dict[str, str] = Field(default_factory=dict)


class ValidationResult(BaseModel):
    syntax: str = "ok"
    static: str = "ok"
    iterations: int = 0

class Metrics(BaseModel):
    p95_latency_ms: float = 0.0
    peak_vram_mb: float = 0.0


class GenerateResponse(BaseModel):
    code: str = Field(description='JSON-строка с Lua-скриптом в формате lua{...}lua, например {"result":"lua{return 1}lua"}')
    status: str = "ok"
    questions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    session_id: str
    iterations: int = 0
    model: str
    validation: ValidationResult = Field(default_factory=ValidationResult)
    metrics: Metrics = Field(default_factory=Metrics)
