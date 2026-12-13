"""FastAPI application entrypoint for SpecSage AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.ai.ollama_client import OllamaClient
from backend.ai.orchestrator import AIOrchestrator
from backend.ai.session_store import ConversationStore
from backend.ai.tool_registry import ToolRegistry
from backend.api.routes import router
from backend.core.config import get_settings
from backend.core.logging import configure_logging
from backend.hardware.inspector import HardwareInspector


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize shared inspector, tool registry, and AI orchestrator."""
    settings = get_settings()
    configure_logging(settings.log_level)

    inspector = HardwareInspector()
    session_store = ConversationStore()
    registry = ToolRegistry(inspector=inspector, session_store=session_store)
    ollama_client = OllamaClient()
    orchestrator = AIOrchestrator(
        registry=registry,
        ollama_client=ollama_client,
        session_store=session_store,
    )

    app.state.inspector = inspector
    app.state.orchestrator = orchestrator
    yield


def create_app() -> FastAPI:
    """Construct and configure the SpecSage AI FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "SpecSage AI — Read-only local Linux hardware inspection and tool-grounded "
            "AI Q&A backend."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
