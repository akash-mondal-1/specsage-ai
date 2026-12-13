"""Validated tool registry exposing read-only hardware inspection tools to the AI."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from backend.ai.session_store import ConversationStore
from backend.core.config import get_settings
from backend.hardware.inspector import HardwareInspector
from backend.schemas.chat import ToolExecutionRecord
from backend.security.policy import SecurityViolationError
from backend.security.sanitizer import sanitize_tool_arguments


class HardwareToolArgs(BaseModel):
    """Strict schema for hardware inspection tool arguments (no arbitrary flags/commands)."""

    model_config = ConfigDict(extra="forbid")
    refresh: bool = False


@dataclass(frozen=True)
class RegisteredTool:
    """Definition of a single allowlisted AI-callable inspection tool."""

    name: str
    description: str
    handler: Callable[[bool | None], BaseModel]


class ToolRegistry:
    """Allowlisted registry that validates, caches, and executes hardware inspection tools."""

    def __init__(
        self,
        inspector: HardwareInspector | None = None,
        session_store: ConversationStore | None = None,
    ) -> None:
        self.inspector = inspector or HardwareInspector()
        self.session_store = session_store or ConversationStore()
        self._tools: dict[str, RegisteredTool] = {
            "get_cpu_info": RegisteredTool(
                name="get_cpu_info",
                description=(
                    "Inspect the CPU model, vendor, architecture, physical/logical core counts, "
                    "clock speeds, cache sizes, and virtualization support."
                ),
                handler=lambda demo: self.inspector.get_cpu_info(demo_mode=demo),
            ),
            "get_memory_info": RegisteredTool(
                name="get_memory_info",
                description=(
                    "Inspect RAM details: installed physical DIMMs (if dmidecode is permitted), "
                    "kernel-visible total RAM, currently available/free RAM, swap, occupied/free "
                    "slots, and maximum supported RAM capacity."
                ),
                handler=lambda demo: self.inspector.get_memory_info(demo_mode=demo),
            ),
            "get_gpu_info": RegisteredTool(
                name="get_gpu_info",
                description=(
                    "Inspect installed GPU(s) and display controllers via lspci, including "
                    "integrated/discrete GPU models, PCI slots, and active kernel drivers."
                ),
                handler=lambda demo: self.inspector.get_gpu_info(demo_mode=demo),
            ),
            "get_storage_info": RegisteredTool(
                name="get_storage_info",
                description=(
                    "Inspect block storage drives, sizes, media type (SSD vs HDD), transport "
                    "protocol, confirmed NVMe status, and mountpoints."
                ),
                handler=lambda demo: self.inspector.get_storage_info(demo_mode=demo),
            ),
            "get_motherboard_info": RegisteredTool(
                name="get_motherboard_info",
                description=(
                    "Inspect motherboard/baseboard vendor, board name, laptop product model, "
                    "BIOS vendor/version/date via /sys/class/dmi/id/ and dmidecode."
                ),
                handler=lambda demo: self.inspector.get_motherboard_info(demo_mode=demo),
            ),
            "get_os_info": RegisteredTool(
                name="get_os_info",
                description=(
                    "Inspect Linux distribution name, kernel version, architecture, hostname, "
                    "and WSL2 environment status."
                ),
                handler=lambda demo: self.inspector.get_os_info(demo_mode=demo),
            ),
            "get_system_overview": RegisteredTool(
                name="get_system_overview",
                description=(
                    "Collect a complete hardware overview across OS, CPU, memory, GPU, storage, "
                    "and motherboard in a single call."
                ),
                handler=lambda demo: self.inspector.get_system_overview(demo_mode=demo),
            ),
        }

    def list_tool_names(self) -> list[str]:
        return list(self._tools.keys())

    def get_ollama_tool_schemas(self) -> list[dict[str, Any]]:
        """Return OpenAI/Ollama-compatible JSON tool definitions."""
        schemas: list[dict[str, Any]] = []
        for tool in self._tools.values():
            schemas.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "refresh": {
                                    "type": "boolean",
                                    "description": "Set true only if fresh re-inspection is required instead of cached telemetry.",
                                }
                            },
                            "additionalProperties": False,
                        },
                    },
                }
            )
        return schemas

    def execute_tool(
        self,
        tool_name: str,
        raw_arguments: Any = None,
        *,
        session_id: str | None = None,
        force_refresh: bool = False,
        demo_mode: bool | None = None,
    ) -> tuple[dict[str, Any], ToolExecutionRecord]:
        """Validate tool name and arguments, check cache, and execute safely."""
        start = time.perf_counter()

        if not isinstance(tool_name, str) or tool_name not in self._tools:
            record = ToolExecutionRecord(
                tool_name=str(tool_name),
                arguments={},
                status="blocked",
                source=[],
                collection_status="blocked",
                duration_ms=0.0,
                summary=f"Blocked unknown or unapproved tool: {tool_name!r}",
            )
            raise SecurityViolationError(record.summary)

        try:
            cleaned_args = sanitize_tool_arguments(raw_arguments)
            parsed_args = HardwareToolArgs.model_validate(cleaned_args)
        except (SecurityViolationError, ValidationError) as exc:
            raise SecurityViolationError(
                f"Invalid arguments for tool {tool_name!r}: {exc}"
            ) from exc

        settings = get_settings()
        eff_demo = settings.specsage_demo_mode if demo_mode is None else demo_mode
        cache_key = f"{tool_name}:demo={eff_demo}"
        should_refresh = force_refresh or parsed_args.refresh

        if session_id and not should_refresh:
            cached = self.session_store.get_cached_tool(
                session_id, cache_key, settings.hardware_cache_ttl_seconds
            )
            if cached is not None:
                duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
                record = ToolExecutionRecord(
                    tool_name=tool_name,
                    arguments=parsed_args.model_dump(),
                    status="cached",
                    source=cached.get("source", []),
                    collection_status=cached.get("collection_status", "unknown"),
                    duration_ms=duration_ms,
                    summary=f"Reused cached {tool_name} telemetry.",
                )
                return cached, record

        tool = self._tools[tool_name]
        model_result = tool.handler(demo_mode)
        payload = model_result.model_dump()
        if session_id:
            self.session_store.set_cached_tool(session_id, cache_key, payload)

        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        record = ToolExecutionRecord(
            tool_name=tool_name,
            arguments=parsed_args.model_dump(),
            status="executed",
            source=payload.get("source", []),
            collection_status=payload.get("collection_status", "unknown"),
            duration_ms=duration_ms,
            summary=f"Executed {tool_name} ({payload.get('collection_status')}).",
        )
        return payload, record
