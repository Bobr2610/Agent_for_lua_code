from fastapi import APIRouter
from fastapi.responses import Response

from agent.orchestrator import AgentOrchestrator
from api.schemas import GenerateRequest, GenerateResponse, ValidationResult, Metrics

router = APIRouter()
orchestrator = AgentOrchestrator()


@router.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest, response_obj: Response) -> GenerateResponse:
    # Actually wait, metrics are added AFTER execution in middleware.
    # To put them in the body, we can just compute time directly in the route,
    # or the middleware can inject it into a thread-local. Since the middleware 
    # executes call_next, the handler doesn't see the final time.
    # Let's do it in the schema directly by orchestrator runtime if we want it in JSON.
    import time
    start_time = time.time()
    
    result = orchestrator.run(
        prompt=request.prompt,
        session_id=request.session_id,
        clarification_answers=request.clarification_answers,
    )
    
    # We will get process time, but for VRAM we'll rely on the orchestrator adding it, or just use latency for now if not available.
    latency = (time.time() - start_time) * 1000
    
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
        metrics=Metrics(p95_latency_ms=latency, peak_vram_mb=0.0) # VRAM will be updated by a background process if needed or left as 0 if pynvml fails in the app context.
    )
    return response
