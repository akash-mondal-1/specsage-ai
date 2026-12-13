"""Chat and AI orchestration Pydantic schemas."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Incoming natural-language hardware Q&A request."""

    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=128)
    model: str | None = Field(default=None, max_length=128)
    mode: Literal["auto", "ollama", "fallback"] = "auto"
    force_refresh: bool = False
    demo_mode: bool | None = None


class ToolExecutionRecord(BaseModel):
    """Audit record for a single tool execution or cache reuse."""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: Literal["executed", "cached", "blocked", "error"]
    source: list[str] = Field(default_factory=list)
    collection_status: str = "unknown"
    duration_ms: float = 0.0
    summary: str = ""


class ChatResponse(BaseModel):
    """Grounded AI assistant response with tool provenance."""

    session_id: str
    answer: str
    engine: Literal["ollama", "deterministic_fallback"]
    model_used: str | None = None
    tools_used: list[ToolExecutionRecord] = Field(default_factory=list)
    evidence_sources: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    prompt_injection_detected: bool = False
    simulated: bool = False
