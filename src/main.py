"""
AI Calendar Assistant — FastAPI application entrypoint.

Run locally:
    uvicorn src.main:app --reload

Endpoints:
    POST /chat        Main conversational booking endpoint
    GET  /healthz      Liveness/readiness probe
"""

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from src.agent.orchestrator import BookingOrchestrator
from src.config import get_settings
from src.models.schemas import ChatRequest, ChatResponse
from src.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Conversational AI agent that books Google Calendar meetings via natural language.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.environment == "development" else [],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

_orchestrator = BookingOrchestrator()


def verify_api_key(x_api_key: str = Header(default=None)) -> None:
    """Simple static API key auth. Swap for OAuth2/JWT in a multi-tenant deployment."""
    if settings.api_key and x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key")


@app.get("/healthz", tags=["system"])
def healthz():
    return {"status": "ok", "service": settings.app_name}


@app.post("/chat", response_model=ChatResponse, tags=["booking"], dependencies=[Depends(verify_api_key)])
def chat(request: ChatRequest):
    """
    Main conversational endpoint. Send a natural-language booking request,
    then reply 'yes'/'no' with the returned session_id to confirm or cancel.
    """
    try:
        return _orchestrator.handle_message(request.message, request.session_id)
    except Exception as exc:
        logger.exception("Unhandled error while processing chat request")
        raise HTTPException(status_code=500, detail="Internal error processing your request.") from exc
