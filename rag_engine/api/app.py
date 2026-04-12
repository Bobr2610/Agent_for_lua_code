import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from loguru import logger
import sys

from rag_engine.api import routes
from rag_engine.config.settings import get_settings

logger.remove()
logger.add(sys.stdout, format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info(f"Starting LocalScript RAG Engine v{settings.VERSION}")
    yield
    logger.info("Shutting down LocalScript RAG Engine")


app = FastAPI(
    title="LocalScript RAG Engine",
    version="1.0.0",
    description="Server-side AI agent for Lua code generation in LowCode",
    lifespan=lifespan,
)

app.include_router(routes.router)


@app.middleware("http")
async def add_metrics_middleware(request: Request, call_next):
    import time
    start_time = time.time()
    response = await call_next(request)
    process_time_ms = (time.time() - start_time) * 1000
    response.headers["X-Process-Time-Ms"] = str(process_time_ms)
    return response


@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "localscript-rag-engine"})


@app.get("/")
def root() -> JSONResponse:
    return JSONResponse({
        "service": "LocalScript RAG Engine",
        "version": "1.0.0",
        "endpoints": {
            "chat": "/api/chat",
            "chat_stream": "/api/chat/stream",
            "query_rag": "/api/query_rag",
            "health": "/health"
        }
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)