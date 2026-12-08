"""HTTP chat server for the Order Support LangChain agent."""

from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException
from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field

from agent import build_agent_executor, run_turn
from db import init_db

_sessions: dict[str, list[BaseMessage]] = {}
_executor = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _executor
    init_db()
    _executor = build_agent_executor()
    yield


app = FastAPI(title="Order Support Agent", lifespan=lifespan)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: str | None = None


class ChatResponse(BaseModel):
    reply: str
    session_id: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "agent": "order-support"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    global _executor
    if _executor is None:
        _executor = build_agent_executor()
    session_id = request.session_id or str(uuid.uuid4())
    history = _sessions.get(session_id, [])
    try:
        reply, updated_history = run_turn(_executor, request.message, history)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    _sessions[session_id] = updated_history
    return ChatResponse(reply=reply, session_id=session_id)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
