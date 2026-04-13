from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Any

from rag_engine.llm.agent_factory import create_rag_agent
from rag_engine.api.stream_helpers import generate_chat_response

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    history: list[dict[str, Any]] | None = None
    session_id: str | None = None
    model: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    message: str
    status: str


@router.post("/chat")
async def chat(request: ChatRequest) -> ChatResponse:
    """Synchronous chat endpoint"""
    history = request.history or []
    
    agent = create_rag_agent(override_model=request.model)
    
    try:
        result = await agent.ainvoke({
            "input": request.message,
            "chat_history": history,
        })
    except Exception as err:
        raise HTTPException(status_code=500, detail=f"agent_error: {str(err)}")
    
    return ChatResponse(
        session_id=request.session_id or "default",
        message=result.get("output", ""),
        status="ok"
    )


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """Streaming chat endpoint"""
    history = request.history or []
    
    async def event_generator():
        try:
            agent = create_rag_agent(override_model=request.model)
            
            async for event in agent.astream({
                "input": request.message,
                "chat_history": history,
            }):
                yield f"data: {event}\n\n"
        except Exception as e:
            yield f"data: {{'error': '{str(e)}'}}\n\n"
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/query_rag")
async def query_rag(question: str, top_k: int = 5):
    """Direct RAG query (bypasses agent)"""
    from rag_engine.retrieval.retriever import get_retriever
    
    retriever = get_retriever()
    results = await retriever.retrieve(question, top_k=top_k)
    
    return {"question": question, "results": results}