import time
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from loguru import logger
import sys

from rag_engine.api.routes_generate import router as generate_router
from rag_engine.config.settings import get_settings

logger.remove()
logger.add(sys.stdout, format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>")


def _get_version() -> str:
    return get_settings().APP_VERSION


app = FastAPI(
    title="LocalScript API",
    version=_get_version(),
    description="Local Lua Coding Assistant API",
)

app.include_router(generate_router)

@app.middleware("http")
async def add_metrics_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time_ms = (time.time() - start_time) * 1000
    response.headers["X-Process-Time-Ms"] = str(process_time_ms)
    return response

@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})
