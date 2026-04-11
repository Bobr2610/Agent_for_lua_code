from fastapi import FastAPI

from api.routes_generate import router as generate_router

app = FastAPI(
    title="LocalScript API",
    version="1.0.0",
    description="Local Lua Coding Assistant API",
)

app.include_router(generate_router)
