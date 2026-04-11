from fastapi import APIRouter

from agent.orchestrator import AgentOrchestrator
from api.schemas import GenerateRequest, GenerateResponse

router = APIRouter()
orchestrator = AgentOrchestrator()


@router.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    result = orchestrator.run(
        prompt=request.prompt,
        session_id=request.session_id,
        clarification_answers=request.clarification_answers,
    )
    return GenerateResponse(**result)
