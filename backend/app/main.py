"""FastAPI application entrypoint mounting REST APIs, MCP Server, and Order Simulator."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.commerce import router as commerce_router
from app.config import get_settings
from app.database.base import Base
from app.database.session import engine
from app.mcp.server import create_mcp_asgi_app, mcp_server
import app.models  # noqa: F401
from app.simulator.order_simulator import run_order_simulator_loop


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Base.metadata.create_all(bind=engine)

    stop_event = asyncio.Event()
    sim_task = None
    if settings.ENABLE_ORDER_SIMULATOR:
        sim_task = asyncio.create_task(run_order_simulator_loop(stop_event))

    async with mcp_server.session_manager.run():
        yield

    if sim_task:
        stop_event.set()
        await sim_task


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Twiggy Genie API",
        version="1.0.0",
        description="AI Food Ordering Agent & Authenticated MCP Server",
        lifespan=lifespan,
    )

    allowed_origins = [
        o.strip() for o in settings.FRONTEND_URL.split(",") if o.strip()
    ]
    if settings.ENVIRONMENT != "production":
        for dev_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
            if dev_origin not in allowed_origins:
                allowed_origins.append(dev_origin)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health():
        return {"status": "ok", "environment": settings.ENVIRONMENT}

    app.include_router(auth_router)
    app.include_router(commerce_router)
    app.include_router(chat_router)

    # Mount official MCP Streamable HTTP server at /mcp
    app.mount("/mcp", create_mcp_asgi_app())

    return app


app = create_app()
