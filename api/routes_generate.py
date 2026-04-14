import asyncio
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

try:
    import pynvml
    PYNVML_AVAILABLE = True
except ImportError:
    PYNVML_AVAILABLE = False

router = APIRouter()
orchestrator = AgentOrchestrator()


class GPUMonitor:
    def __init__(self):
        self.peak_vram_mb = 0.0
        self.running = False
        self.device_count = 0
        if PYNVML_AVAILABLE:
            try:
                pynvml.nvmlInit()
                self.device_count = pynvml.nvmlDeviceGetCount()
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
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                info = pynvml.nvmlDeviceGetMemoryInfo(handle)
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
    start_time = time.time()
    try:
        result = orchestrator.run(
            prompt=request.prompt,
            session_id=request.session_id,
            clarification_answers=request.clarification_answers,
            permission_replies=request.permission_replies,
        )
    except Exception as err:
        peak_vram = gpu.stop()
        latency = int((time.time() - start_time) * 1000)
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
                latency_ms=latency,
                refine_stop_reason="route_exception",
                retrieval_top_scores=[],
                retriever_config_errors=[],
                runtime_config_errors=[],
            ),
            validation=ValidationResult(syntax="error", static="error", iterations=0),
            metrics=Metrics(p95_latency_ms=latency, peak_vram_mb=peak_vram),
        )
    finally:
        peak_vram = gpu.stop()
        latency = int((time.time() - start_time) * 1000)

    if "code" not in result or "status" not in result:
        return GenerateResponse(
            code="",
            status="error",
            questions=result.get("questions", []),
            permission_requests=result.get("permission_requests", []),
            errors=["missing_required_fields: code or status not in result"],
            session_id=request.session_id or "ephemeral",
            iterations=result.get("iterations", 0),
            model=result.get("model", ""),
            generation=GenerationMeta(
                source="fallback",
                attempts=0,
                used_fallback=True,
                fallback_reason="missing_result_keys",
            ),
            runtime=RuntimeMeta(
                latency_ms=latency,
                refine_stop_reason="missing_result_keys",
                retrieval_top_scores=[],
                retriever_config_errors=[],
                runtime_config_errors=[],
            ),
            validation=ValidationResult(syntax="error", static="error", iterations=0),
            metrics=Metrics(p95_latency_ms=latency, peak_vram_mb=peak_vram),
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
        latency_ms=runtime_data.get("latency_ms", latency),
        refine_stop_reason=runtime_data.get("refine_stop_reason", "none"),
        retrieval_top_scores=[
            RetrievalScore(name=item.get("name", ""), score=item.get("score", 0.0))
            for item in runtime_data.get("retrieval_top_scores", [])
        ],
        retriever_config_errors=runtime_data.get("retriever_config_errors", []),
        runtime_config_errors=runtime_data.get("runtime_config_errors", []),
    )
    return GenerateResponse(
        code=result.get("code", ""),
        status=result.get("status", ""),
        questions=result.get("questions", []),
        permission_requests=result.get("permission_requests", []),
        errors=result.get("errors", []),
        session_id=result.get("session_id") or request.session_id or "ephemeral",
        iterations=result.get("iterations", 0),
        model=result.get("model") or orchestrator.generator.model,
        generation=generation,
        runtime=runtime,
        validation=validation,
        metrics=Metrics(p95_latency_ms=latency, peak_vram_mb=peak_vram),
    )


@router.post("/generate/stream")
async def generate_stream(request: GenerateRequest) -> StreamingResponse:
    async def event_iter():
        try:
            loop = asyncio.get_running_loop()
            def run_sync():
                return orchestrator.run_stream(
                    prompt=request.prompt,
                    session_id=request.session_id,
                    clarification_answers=request.clarification_answers,
                    permission_replies=request.permission_replies,
                )
            sync_gen = await loop.run_in_executor(None, run_sync)
            for event in sync_gen:
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0)
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_iter(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )