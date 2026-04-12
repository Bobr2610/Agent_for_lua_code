import time
import threading
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
import json

from agent.core.orchestrator import AgentOrchestrator
from api.schemas import (
    GenerateRequest,
    GenerateResponse,
    GenerationMeta,
    Metrics,
    RetrievalScore,
    RuntimeMeta,
    ValidationResult,
)

router = APIRouter()
orchestrator = AgentOrchestrator()

PYNVML_AVAILABLE = False
_pynvml = None
try:
    import pynvml
    PYNVML_AVAILABLE = True
    _pynvml = pynvml
except ImportError:
    pass


class GPUMonitor:
    def __init__(self):
        self.peak_vram_mb = 0.0
        self.running = False
        self.device_count = 0
        if PYNVML_AVAILABLE:
            try:
                _pynvml.nvmlInit()
                self.device_count = _pynvml.nvmlDeviceGetCount()
            except Exception:
                pass

    def start(self):
        self.peak_vram_mb = 0.0
        if self.device_count == 0:
            return
        self.running = True
        self.thread = threading.Thread(target=self._monitor, daemon=True)
        self.thread.start()

    def _monitor(self):
        while self.running:
            try:
                handle = _pynvml.nvmlDeviceGetHandleByIndex(0)
                info = _pynvml.nvmlDeviceGetMemoryInfo(handle)
                vram_mb = info.used / 1024 / 1024
                if vram_mb > self.peak_vram_mb:
                    self.peak_vram_mb = vram_mb
            except Exception:
                pass
            time.sleep(0.1)

    def stop(self):
        self.running = False
        if hasattr(self, "thread") and self.thread.is_alive():
            self.thread.join(timeout=1)
        return self.peak_vram_mb


@router.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest) -> GenerateResponse:
    gpu = GPUMonitor()
    gpu.start()
    try:
        result = orchestrator.run(
            prompt=request.prompt,
            session_id=request.session_id,
            clarification_answers=request.clarification_answers,
            permission_replies=request.permission_replies,
        )
    except Exception as err:
        gpu.stop()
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
    finally:
        peak_vram = gpu.stop()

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
            RetrievalScore(name=item.get("name", ""), score=item.get("score", 0.0))
            for item in runtime_data.get("retrieval_top_scores", [])
        ],
        retriever_config_errors=runtime_data.get("retriever_config_errors", []),
        runtime_config_errors=runtime_data.get("runtime_config_errors", []),
    )
    return GenerateResponse(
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
        metrics=Metrics(p95_latency_ms=runtime.latency_ms, peak_vram_mb=peak_vram),
    )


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