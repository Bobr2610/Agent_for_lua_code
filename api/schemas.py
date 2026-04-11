from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, description="Текст задачи на естественном языке")
    session_id: str | None = Field(default=None)
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    permission_replies: dict[str, str] = Field(default_factory=dict)


class ValidationResult(BaseModel):
    syntax: str = "ok"
    static: str = "ok"
    iterations: int = 0

class Metrics(BaseModel):
    p95_latency_ms: float = 0.0
    peak_vram_mb: float = 0.0


class GenerationMeta(BaseModel):
    source: str = "model"
    attempts: int = 1
    used_fallback: bool = False
    fallback_reason: str = ""


class RetrievalScore(BaseModel):
    name: str = ""
    score: float = 0.0


class RuntimeMeta(BaseModel):
    latency_ms: int = 0
    refine_stop_reason: str = "none"
    retrieval_top_scores: list[RetrievalScore] = Field(default_factory=list)
    retriever_config_errors: list[str] = Field(default_factory=list)
    runtime_config_errors: list[str] = Field(default_factory=list)


class GenerateResponse(BaseModel):
    code: str = Field(description='JSON-строка с Lua-скриптом в формате lua{...}lua, например {"result":"lua{return 1}lua"}')
    status: str = "ok"
    questions: list[str] = Field(default_factory=list)
    permission_requests: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    session_id: str
    iterations: int = 0
    model: str
    generation: GenerationMeta = Field(default_factory=GenerationMeta)
    runtime: RuntimeMeta = Field(default_factory=RuntimeMeta)
    validation: ValidationResult = Field(default_factory=ValidationResult)
    metrics: Metrics = Field(default_factory=Metrics)
