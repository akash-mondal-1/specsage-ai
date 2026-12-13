"""HTTP client for communicating with the SpecSage AI FastAPI backend."""

import os
from typing import Any

import requests


def get_backend_url() -> str:
    return os.environ.get("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")


class BackendClient:
    """Thin REST client for SpecSage AI backend endpoints."""

    def __init__(self, base_url: str | None = None, timeout: float = 15.0) -> None:
        self.base_url = (base_url or get_backend_url()).rstrip("/")
        self.timeout = timeout

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        resp = requests.get(f"{self.base_url}{path}", params=params, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def get_health(self) -> dict[str, Any]:
        return self._get("/health")

    def get_capabilities(self) -> dict[str, Any]:
        return self._get("/api/v1/system/capabilities")

    def get_overview(self, demo: bool | None = None) -> dict[str, Any]:
        params = {"demo": str(demo).lower()} if demo is not None else None
        return self._get("/api/v1/hardware/overview", params=params)

    def get_hardware_section(self, section: str, demo: bool | None = None) -> dict[str, Any]:
        params = {"demo": str(demo).lower()} if demo is not None else None
        return self._get(f"/api/v1/hardware/{section}", params=params)

    def send_chat(
        self,
        *,
        message: str,
        session_id: str | None = None,
        model: str | None = None,
        mode: str = "auto",
        force_refresh: bool = False,
        demo_mode: bool | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "message": message,
            "mode": mode,
            "force_refresh": force_refresh,
        }
        if session_id:
            payload["session_id"] = session_id
        if model:
            payload["model"] = model
        if demo_mode is not None:
            payload["demo_mode"] = demo_mode

        resp = requests.post(
            f"{self.base_url}/api/v1/chat",
            json=payload,
            timeout=65.0,
        )
        resp.raise_for_status()
        return resp.json()

    def clear_session(self, session_id: str) -> None:
        requests.delete(f"{self.base_url}/api/v1/chat/{session_id}", timeout=5.0)
