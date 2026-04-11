from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, description="Текст задачи на естественном языке")
    session_id: str | None = Field(default=None)
    clarification_answers: dict[str, str] = Field(default_factory=dict)


class GenerateResponse(BaseModel):
    code: str
    status: str = "ok"
    questions: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    session_id: str
    iterations: int = 0
    model: str
