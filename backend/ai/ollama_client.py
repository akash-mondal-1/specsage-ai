"""Local Ollama HTTP client for model discovery and tool-enabled chat."""

from typing import Any

import httpx

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.schemas.system import OllamaStatus

logger = get_logger(__name__)


class OllamaError(RuntimeError):
    """Raised when Ollama cannot be reached or returns an invalid response."""


class OllamaClient:
    """Lightweight client for local Ollama REST API (/api/tags and /api/chat)."""

    def __init__(
        self,
        base_url: str | None = None,
        default_model: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.default_model = default_model or settings.ollama_model
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.ollama_timeout_seconds
        )

    async def get_status(self) -> OllamaStatus:
        """Probe local Ollama service and return installed models."""
        try:
            async with httpx.AsyncClient(timeout=1.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return OllamaStatus(
                available=True,
                base_url=self.base_url,
                configured_model=self.default_model,
                installed_models=models,
            )
        except Exception as exc:
            return OllamaStatus(
                available=False,
                base_url=self.base_url,
                configured_model=self.default_model,
                installed_models=[],
                error=str(exc),
            )

    def pick_best_model(self, requested: str | None, installed: list[str]) -> str:
        """Select requested model, configured default, or best available compatible local model."""
        if requested:
            if not installed or requested in installed:
                return requested
            # Partial tag match (e.g. 'qwen2.5:3b' matching 'qwen2.5:3b-instruct')
            for m in installed:
                if m.startswith(requested):
                    return m

        if self.default_model in installed or not installed:
            return self.default_model

        preferred_prefixes = ("qwen2.5", "qwen3", "llama3.2", "llama3.1", "mistral", "granite")
        for prefix in preferred_prefixes:
            for m in installed:
                if m.lower().startswith(prefix):
                    return m
        return installed[0]

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        model: str,
    ) -> dict[str, Any]:
        """Send a non-streaming /api/chat request with tool schemas to Ollama."""
        payload = {
            "model": model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "options": {
                "temperature": 0.1,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(f"{self.base_url}/api/chat", json=payload)
                resp.raise_for_status()
                data = resp.json()
            if "message" not in data:
                raise OllamaError("Ollama response missing 'message' field.")
            return data["message"]
        except httpx.HTTPError as exc:
            raise OllamaError(f"Ollama HTTP error: {exc}") from exc
        except ValueError as exc:
            raise OllamaError(f"Invalid JSON from Ollama: {exc}") from exc
