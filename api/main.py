import time
import threading
import pynvml
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from loguru import logger
import sys

from api.routes_generate import router as generate_router

logger.remove()
logger.add(sys.stdout, format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>")

app = FastAPI(
    title="LocalScript API",
    version="1.0.0",
    description="Local Lua Coding Assistant API",
)

app.include_router(generate_router)

# Monitor GPU memory in a background thread for a request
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

@app.middleware("http")
async def add_metrics_middleware(request: Request, call_next):
    monitor = GPUMonitor()
    start_time = time.time()
    
    monitor.start()
    response = await call_next(request)
    peak_vram = monitor.stop()
    
    process_time_ms = (time.time() - start_time) * 1000
    
    # Pass metrics via headers so routes can read them
    response.headers["X-Process-Time-Ms"] = str(process_time_ms)
    response.headers["X-Peak-VRAM-Mb"] = str(peak_vram)
    return response

@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})
