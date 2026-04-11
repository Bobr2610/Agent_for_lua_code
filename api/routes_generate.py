from fastapi import APIRouter

from agent.orchestrator import AgentOrchestrator
from api.schemas import GenerateRequest, GenerateResponse, ValidationResult

router = APIRouter()
orchestrator = AgentOrchestrator()


@router.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    result = orchestrator.run(
        prompt=request.prompt,
        session_id=request.session_id,
        clarification_answers=request.clarification_answers,
    )
    validation_data = result.get("validation", {})
    validation = ValidationResult(
        syntax=validation_data.get("syntax", "ok"),
        static=validation_data.get("static", "ok"),
        iterations=validation_data.get("iterations", 0),
    )
    response = GenerateResponse(
        code=result["code"],
        status=result["status"],
        questions=result.get("questions", []),
        errors=result.get("errors", []),
        session_id=result["session_id"],
        iterations=result.get("iterations", 0),
        model=result.get("model", ""),
        validation=validation,
    )
    return response
