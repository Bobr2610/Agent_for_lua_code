from fastapi import FastAPI
from fastapi.responses import JSONResponse

from api.routes_generate import router as generate_router

app = FastAPI(
    title="LocalScript API",
    version="1.0.0",
    description="Local Lua Coding Assistant API",
)

app.include_router(generate_router)


@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})
