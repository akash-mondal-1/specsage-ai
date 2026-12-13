"""In-process safe simulated client for Streamlit Community Cloud demo deployment.

Strictly locked to simulated Linux laptop telemetry: never executes host OS commands,
never reads host /proc or /sys paths, and never exposes container/server hardware details.
"""

import asyncio
from datetime import UTC, datetime
from typing import Any

from backend.ai.orchestrator import AIOrchestrator
from backend.ai.session_store import ConversationStore
from backend.ai.tool_registry import ToolRegistry
from backend.hardware import demo_data
from backend.hardware.inspector import HardwareInspector
from backend.schemas.chat import ChatRequest


class CloudDemoClient:
    """Drop-in replacement for BackendClient locked to simulated demo telemetry."""

    def __init__(self) -> None:
        self.base_url = "in-process://cloud-simulated-demo"
        self._session_store = ConversationStore()
        self._inspector = HardwareInspector(demo_mode=True)
        self._registry = ToolRegistry(inspector=self._inspector, session_store=self._session_store)
        self._orchestrator = AIOrchestrator(
            registry=self._registry,
            session_store=self._session_store,
        )

    def get_health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "app_name": "SpecSage AI (Cloud Demo)",
            "version": "1.0.0",
            "host_os": "Simulated Linux Laptop",
            "is_linux": True,
            "is_wsl": False,
            "demo_mode": True,
            "ollama_available": False,
            "ollama_model": "deterministic-planner-v1 (Cloud Demo)",
        }

    def get_overview(self, demo: bool | None = None) -> dict[str, Any]:
        return demo_data.get_simulated_system_overview().model_dump()

    def get_hardware_section(self, section: str, demo: bool | None = None) -> dict[str, Any]:
        mapping = {
            "overview": demo_data.get_simulated_system_overview,
            "cpu": demo_data.get_simulated_cpu_info,
            "memory": demo_data.get_simulated_memory_info,
            "gpu": demo_data.get_simulated_gpu_info,
            "storage": demo_data.get_simulated_storage_info,
            "motherboard": demo_data.get_simulated_motherboard_info,
            "os": demo_data.get_simulated_os_info,
        }
        builder = mapping.get(section, demo_data.get_simulated_system_overview)
        return builder().model_dump()

    def get_capabilities(self) -> dict[str, Any]:
        # Intentionally does NOT probe the cloud host OS or server paths
        return {
            "host_os": "Cloud Sandbox (Simulated Demo Active)",
            "is_linux": True,
            "is_wsl": False,
            "wsl_notes": (
                "Public Cloud Demo Mode: Host inspection is disabled. Displaying simulated "
                "utility availability for an Ubuntu 24.04 LTS laptop profile."
            ),
            "demo_mode": True,
            "last_scan_at": datetime.now(UTC).isoformat(),
            "utilities": {
                "lscpu": {"name": "lscpu", "available": True, "path": "simulated:/usr/bin/lscpu", "note": "Simulated CPU topology"},
                "free": {"name": "free", "available": True, "path": "simulated:/usr/bin/free", "note": "Simulated memory stats"},
                "lsblk": {"name": "lsblk", "available": True, "path": "simulated:/usr/bin/lsblk", "note": "Simulated block devices"},
                "lspci": {"name": "lspci", "available": True, "path": "simulated:/usr/bin/lspci", "note": "Simulated PCIe devices"},
                "dmidecode": {"name": "dmidecode", "available": True, "path": "simulated:/usr/sbin/dmidecode", "note": "Simulated SMBIOS tables"},
                "uname": {"name": "uname", "available": True, "path": "simulated:/usr/bin/uname", "note": "Simulated kernel info"},
            },
            "paths": {
                "/proc/meminfo": {"path": "/proc/meminfo", "exists": True, "readable": True, "error": "Simulated"},
                "/proc/cpuinfo": {"path": "/proc/cpuinfo", "exists": True, "readable": True, "error": "Simulated"},
                "/etc/os-release": {"path": "/etc/os-release", "exists": True, "readable": True, "error": "Simulated"},
                "/sys/class/dmi/id/board_name": {"path": "/sys/class/dmi/id/board_name", "exists": True, "readable": True, "error": "Simulated"},
                "/sys/block": {"path": "/sys/block", "exists": True, "readable": True, "error": "Simulated"},
            },
            "ollama": {
                "available": False,
                "base_url": "disabled-in-cloud-demo",
                "configured_model": "qwen2.5:3b-instruct",
                "installed_models": [],
                "error": "Local Ollama is not bundled in Streamlit Cloud; running deterministic local tool planner.",
            },
        }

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
        # Force deterministic fallback & simulated telemetry in public cloud demo
        req = ChatRequest(
            message=message,
            session_id=session_id,
            model=None,
            mode="fallback",
            force_refresh=force_refresh,
            demo_mode=True,
        )
        res = asyncio.run(self._orchestrator.handle_chat(req))
        return res.model_dump()

    def clear_session(self, session_id: str) -> None:
        self._session_store.clear_session(session_id)
