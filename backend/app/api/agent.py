"""Agent chat endpoint with SSE streaming."""
import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.genie import ConversationManager, run_agent
from app.auth.dependencies import get_current_user
from app.database.base import get_db
from app.models.user import User

router = APIRouter(prefix="/api/agent", tags=["agent"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@router.post("/chat")
async def chat(
    req: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    async def event_stream():
        async for evt in run_agent(req.message, current_user, db):
            payload = json.dumps(evt["data"])
            yield f"event: {evt['event']}\ndata: {payload}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversation")
def get_conversation(current_user: User = Depends(get_current_user)):
    return {"messages": ConversationManager.get_history(current_user.id)}


@router.delete("/conversation")
def clear_conversation(current_user: User = Depends(get_current_user)):
    ConversationManager.clear(current_user.id)
    return {"status": "cleared"}
