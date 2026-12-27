"""
Twiggy Genie — FastAPI application entry point.
Mounts: REST API, MCP Streamable HTTP endpoint at /mcp, health check.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import app.models  # noqa: F401
from app.api.agent import router as agent_router
from app.api.auth import eval_router, router as auth_router
from app.api.cart import router as cart_router
from app.api.orders import router as orders_router
from app.api.restaurants import router as restaurants_router
from app.core.config import settings
from app.database.base import create_tables
from app.mcp.server import handle_mcp_request
from app.simulator.order_simulator import start_simulator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("twiggy_genie")


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    scheduler = start_simulator(app) if settings.ENABLE_SIMULATOR else None
    yield
    if scheduler is not None:
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass


app = FastAPI(
    title="Twiggy Genie API",
    version="1.0.0",
    description="AI-powered food ordering platform using MCP",
    lifespan=lifespan,
)

allowed_origins = list({
    settings.FRONTEND_URL.rstrip("/"),
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
})

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(eval_router)
app.include_router(restaurants_router)
app.include_router(cart_router)
app.include_router(orders_router)
app.include_router(agent_router)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "twiggy-genie-api",
        "version": "1.0.0",
        "ai_configured": bool(settings.GEMINI_API_KEY),
    }


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    """
    MCP Streamable HTTP endpoint.
    Accepts JSON-RPC 2.0 requests authenticated with a user bearer token.
    """
    return await handle_mcp_request(request)


@app.get("/mcp")
@app.delete("/mcp")
async def mcp_method_not_allowed():
    return JSONResponse(
        {"error": "Use POST /mcp with JSON-RPC 2.0 requests."},
        status_code=405,
        headers={"Allow": "POST"},
    )
