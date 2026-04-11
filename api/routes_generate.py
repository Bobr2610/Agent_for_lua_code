from fastapi import APIRouter
from fastapi.responses import StreamingResponse
import json

from agent.orchestrator import AgentOrchestrator
from api.schemas import GenerateRequest, GenerateResponse, GenerationMeta, RetrievalScore, RuntimeMeta, ValidationResult

router = APIRouter()
orchestrator = AgentOrchestrator()


@router.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    try:
        result = orchestrator.run(
            prompt=request.prompt,
            session_id=request.session_id,
            clarification_answers=request.clarification_answers,
            permission_replies=request.permission_replies,
        )
    except Exception as err:
        return GenerateResponse(
            code="",
            status="error",
            questions=[],
            permission_requests=[],
            errors=[f"internal_error: {err}"],
            session_id=request.session_id or "ephemeral",
            iterations=0,
            model="",
            generation=GenerationMeta(
                source="fallback",
                attempts=0,
                used_fallback=True,
                fallback_reason="route_exception",
            ),
            runtime=RuntimeMeta(
                latency_ms=0,
                refine_stop_reason="route_exception",
                retrieval_top_scores=[],
                retriever_config_errors=[],
                runtime_config_errors=[],
            ),
            validation=ValidationResult(syntax="error", static="error", iterations=0),
        )

    validation_data = result.get("validation", {})
    generation_data = result.get("generation", {})
    runtime_data = result.get("runtime", {})
    validation = ValidationResult(
        syntax=validation_data.get("syntax", "ok"),
        static=validation_data.get("static", "ok"),
        iterations=validation_data.get("iterations", 0),
    )
    generation = GenerationMeta(
        source=generation_data.get("source", "model"),
        attempts=generation_data.get("attempts", 1),
        used_fallback=generation_data.get("used_fallback", False),
        fallback_reason=generation_data.get("fallback_reason", ""),
    )
    runtime = RuntimeMeta(
        latency_ms=runtime_data.get("latency_ms", 0),
        refine_stop_reason=runtime_data.get("refine_stop_reason", "none"),
        retrieval_top_scores=[
            RetrievalScore(
                name=item.get("name", ""),
                score=item.get("score", 0.0),
            )
            for item in runtime_data.get("retrieval_top_scores", [])
        ],
        retriever_config_errors=runtime_data.get("retriever_config_errors", []),
        runtime_config_errors=runtime_data.get("runtime_config_errors", []),
    )
    response = GenerateResponse(
        code=result["code"],
        status=result["status"],
        questions=result.get("questions", []),
        permission_requests=result.get("permission_requests", []),
        errors=result.get("errors", []),
        session_id=result["session_id"],
        iterations=result.get("iterations", 0),
        model=result.get("model", ""),
        generation=generation,
        runtime=runtime,
        validation=validation,
    )
    return response


@router.post("/generate/stream")
def generate_stream(request: GenerateRequest) -> StreamingResponse:
    def event_iter():
        for event in orchestrator.run_stream(
            prompt=request.prompt,
            session_id=request.session_id,
            clarification_answers=request.clarification_answers,
            permission_replies=request.permission_replies,
        ):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_iter(), media_type="text/event-stream")
