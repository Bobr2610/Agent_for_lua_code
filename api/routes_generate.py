import time
import threading
import pynvml
from fastapi import APIRouter
from fastapi.responses import Response

from agent.orchestrator import AgentOrchestrator
from api.schemas import GenerateRequest, GenerateResponse, ValidationResult, Metrics

router = APIRouter()
orchestrator = AgentOrchestrator()

class GPUMonitor:
    def __init__(self):
        self.peak_vram_mb = 0.0
        self.running = False
        try:
            pynvml.nvmlInit()
            self.device_count = pynvml.nvmlDeviceGetCount()
        except:
            self.device_count = 0

    def start(self):
        self.peak_vram_mb = 0.0
        if self.device_count == 0:
            return
        self.running = True
        self.thread = threading.Thread(target=self._monitor)
        self.thread.start()

    def _monitor(self):
        while self.running:
            try:
                handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                vram_mb = info.used / 1024 / 1024
                if vram_mb > self.peak_vram_mb:
                    self.peak_vram_mb = vram_mb
            except Exception as e:
                pass
            time.sleep(0.1)

    def stop(self):
        self.running = False
        if hasattr(self, 'thread') and self.thread.is_alive():
            self.thread.join()
        return self.peak_vram_mb

@router.post("/generate", response_model=GenerateResponse)
def generate(request: GenerateRequest, response_obj: Response) -> GenerateResponse:
    start_time = time.time()
    monitor = GPUMonitor()
    monitor.start()
    
    result = orchestrator.run(
        prompt=request.prompt,
        session_id=request.session_id,
        clarification_answers=request.clarification_answers,
    )
    
    peak_vram = monitor.stop()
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
        metrics=Metrics(p95_latency_ms=latency, peak_vram_mb=peak_vram)
    )
    return response
