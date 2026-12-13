"""System health and capabilities Pydantic schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Backend health check response."""

    status: Literal["ok", "degraded"] = "ok"
    app_name: str
    version: str
    host_os: str
    is_linux: bool
    is_wsl: bool
    demo_mode: bool
    ollama_available: bool
    ollama_model: str


class UtilityStatus(BaseModel):
    """Availability status of a Linux CLI utility."""

    name: str
    available: bool
    path: str | None = None
    note: str | None = None


class PathStatus(BaseModel):
    """Availability and readability of a procfs/sysfs/etc path."""

    path: str
    exists: bool
    readable: bool
    error: str | None = None


class OllamaStatus(BaseModel):
    """Local Ollama runtime status."""

    available: bool
    base_url: str
    configured_model: str
    installed_models: list[str] = Field(default_factory=list)
    error: str | None = None


class CapabilitiesReport(BaseModel):
    """Comprehensive system inspection and AI capability report."""

    host_os: str
    is_linux: bool
    is_wsl: bool
    wsl_notes: str | None = None
    demo_mode: bool
    last_scan_at: str | None = None
    utilities: dict[str, UtilityStatus] = Field(default_factory=dict)
    paths: dict[str, PathStatus] = Field(default_factory=dict)
    ollama: OllamaStatus
    security_mode: str = "strict_allowlist_read_only"
