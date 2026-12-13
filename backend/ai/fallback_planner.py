"""Deterministic tool planner and grounded response builder when Ollama is unavailable."""

import re
from typing import Any

from backend.ai.session_store import SessionState
from backend.ai.tool_registry import ToolRegistry
from backend.schemas.chat import ToolExecutionRecord


class DeterministicPlanner:
    """Rule-based fallback planner that runs the same validated hardware tools as the LLM."""

    TOPIC_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
        (
            "memory",
            "get_memory_info",
            re.compile(
                r"\b(ram|memory|mem|dimm|sodimm|so-dimm|slots?|upgrade|swap|gigabytes?|gib)\b",
                re.I,
            ),
        ),
        (
            "cpu",
            "get_cpu_info",
            re.compile(
                r"\b(cpu|processor|cores?|threads?|clock|ghz|mhz|cache|ryzen|intel|amd|virtualization)\b",
                re.I,
            ),
        ),
        (
            "storage",
            "get_storage_info",
            re.compile(
                r"\b(ssd|hdd|nvme|storage|disk|drive|lsblk|partition|mount|capacity|sata)\b",
                re.I,
            ),
        ),
        (
            "gpu",
            "get_gpu_info",
            re.compile(
                r"\b(gpu|graphics|vga|nvidia|radeon|geforce|rtx|gtx|display|video\s+card|driver)\b",
                re.I,
            ),
        ),
        (
            "motherboard",
            "get_motherboard_info",
            re.compile(
                r"\b(motherboard|mainboard|baseboard|bios|uefi|laptop\s+model|vendor|chassis|dmi)\b",
                re.I,
            ),
        ),
        (
            "os",
            "get_os_info",
            re.compile(
                r"\b(os|operating\s+system|linux|ubuntu|distro|kernel|wsl|hostname|architecture)\b",
                re.I,
            ),
        ),
    )

    OVERVIEW_PATTERN = re.compile(
        r"\b(overview|all\s+specs|full\s+specs|everything|summary|system\s+info|my\s+laptop|hardware\s+specs?)\b",
        re.I,
    )

    def select_tools(self, message: str, session: SessionState) -> tuple[list[str], str | None]:
        """Determine which hardware tools to call based on user query and conversation topic."""
        if self.OVERVIEW_PATTERN.search(message):
            return ["get_system_overview"], "overview"

        selected_tools: list[str] = []
        topics: list[str] = []
        for topic, tool_name, pattern in self.TOPIC_PATTERNS:
            if pattern.search(message):
                selected_tools.append(tool_name)
                topics.append(topic)

        # Follow-up resolution using previous conversation topic
        if not selected_tools and session.last_topic:
            follow_up_cues = re.compile(
                r"\b(it|that|this|them|those|available|occupied|free|slots?|upgrade|faster|driver|model|confirm|more|evidence|sources?|proof)\b",
                re.I,
            )
            if follow_up_cues.search(message):
                topic_to_tool = {
                    "memory": "get_memory_info",
                    "cpu": "get_cpu_info",
                    "storage": "get_storage_info",
                    "gpu": "get_gpu_info",
                    "motherboard": "get_motherboard_info",
                    "os": "get_os_info",
                    "overview": "get_system_overview",
                }
                mapped = topic_to_tool.get(session.last_topic)
                if mapped:
                    return [mapped], session.last_topic

        if not selected_tools:
            return ["get_system_overview"], "overview"

        return selected_tools, topics[0] if len(topics) == 1 else "overview"

    def run(
        self,
        message: str,
        session: SessionState,
        registry: ToolRegistry,
        *,
        force_refresh: bool = False,
        demo_mode: bool | None = None,
    ) -> tuple[str, list[ToolExecutionRecord], list[str], list[str], bool, str | None]:
        """Execute selected tools and format a strictly evidence-backed response."""
        tool_names, primary_topic = self.select_tools(message, session)
        records: list[ToolExecutionRecord] = []
        results: dict[str, dict[str, Any]] = {}
        sources: list[str] = []
        warnings: list[str] = []
        simulated = False

        for tool_name in tool_names:
            payload, record = registry.execute_tool(
                tool_name,
                {"refresh": force_refresh},
                session_id=session.session_id,
                force_refresh=force_refresh,
                demo_mode=demo_mode,
            )
            results[tool_name] = payload
            records.append(record)
            sources.extend(payload.get("source", []))
            warnings.extend(payload.get("warnings", []))
            if payload.get("simulated"):
                simulated = True

        answer = self._synthesize_answer(message, results)
        return (
            answer,
            records,
            sorted(set(sources)),
            list(dict.fromkeys(warnings)),
            simulated,
            primary_topic,
        )

    def _synthesize_answer(self, message: str, results: dict[str, dict[str, Any]]) -> str:
        sections: list[str] = []

        if "get_system_overview" in results:
            ov = results["get_system_overview"]
            sections.append(self._format_os(ov["os"]))
            sections.append(self._format_cpu(ov["cpu"]))
            sections.append(self._format_memory(ov["memory"], message))
            sections.append(self._format_gpu(ov["gpu"]))
            sections.append(self._format_storage(ov["storage"]))
            sections.append(self._format_motherboard(ov["motherboard"]))
        else:
            if "get_os_info" in results:
                sections.append(self._format_os(results["get_os_info"]))
            if "get_cpu_info" in results:
                sections.append(self._format_cpu(results["get_cpu_info"]))
            if "get_memory_info" in results:
                sections.append(self._format_memory(results["get_memory_info"], message))
            if "get_gpu_info" in results:
                sections.append(self._format_gpu(results["get_gpu_info"]))
            if "get_storage_info" in results:
                sections.append(self._format_storage(results["get_storage_info"]))
            if "get_motherboard_info" in results:
                sections.append(self._format_motherboard(results["get_motherboard_info"]))

        return "\n\n".join(s for s in sections if s)

    @staticmethod
    def _format_unavailable(title: str, data: dict[str, Any]) -> str:
        errs = data.get("errors") or data.get("warnings") or ["No telemetry returned."]
        return f"**{title}** (`{data.get('collection_status', 'unavailable')}`): " + " ".join(errs)

    def _format_cpu(self, data: dict[str, Any]) -> str:
        if data.get("collection_status") == "unavailable":
            return self._format_unavailable("CPU", data)
        parts = [f"**CPU** (source: `{', '.join(data.get('source', [])) or 'none'}`):"]
        if data.get("model_name"):
            parts.append(f"- **Processor:** {data['model_name']}")
        if data.get("architecture"):
            parts.append(f"- **Architecture:** {data['architecture']}")
        if data.get("physical_cores") is not None or data.get("logical_cores") is not None:
            parts.append(
                f"- **Cores / Threads:** {data.get('physical_cores', 'unknown')} physical cores, "
                f"{data.get('logical_cores', 'unknown')} logical CPUs"
            )
        if data.get("max_clock_mhz"):
            parts.append(f"- **Max Clock:** {data['max_clock_mhz']} MHz")
        elif data.get("current_clock_mhz"):
            parts.append(f"- **Current Clock:** {data['current_clock_mhz']} MHz")
        if data.get("l3_cache"):
            parts.append(f"- **L3 Cache:** {data['l3_cache']}")
        if data.get("virtualization"):
            parts.append(f"- **Virtualization:** {data['virtualization']}")
        return "\n".join(parts)

    def _format_memory(self, data: dict[str, Any], message: str) -> str:
        if data.get("collection_status") == "unavailable":
            return self._format_unavailable("Memory (RAM)", data)
        parts = [f"**Memory (RAM)** (source: `{', '.join(data.get('source', [])) or 'none'}`):"]
        if data.get("installed_physical_ram_gib") is not None:
            parts.append(
                f"- **Installed Physical RAM (SMBIOS):** {data['installed_physical_ram_gib']} GiB"
            )
        if data.get("total_visible_ram_gib") is not None:
            parts.append(
                f"- **Kernel-Visible Total RAM:** {data['total_visible_ram_gib']} GiB"
            )
        if data.get("available_ram_gib") is not None:
            parts.append(
                f"- **Currently Available RAM:** {data['available_ram_gib']} GiB "
                f"(Used: {data.get('used_ram_gib', 'unknown')} GiB, Free: {data.get('free_ram_gib', 'unknown')} GiB)"
            )
        if data.get("swap_total_gib") is not None:
            parts.append(
                f"- **Swap:** {data['swap_total_gib']} GiB total ({data.get('swap_free_gib', 'unknown')} GiB free)"
            )

        if data.get("upgrade_assessment_status") == "confirmed":
            parts.append(
                f"- **Slots:** {data.get('occupied_slots')} occupied / {data.get('total_slots')} total "
                f"({data.get('free_slots')} free)"
            )
            if data.get("max_supported_ram_gib") is not None:
                parts.append(
                    f"- **Max Supported RAM:** {data['max_supported_ram_gib']} GiB"
                )
            modules = [m for m in data.get("modules", []) if m.get("populated")]
            if modules:
                dimm_desc = ", ".join(
                    f"{m.get('locator') or 'DIMM'}: {m.get('size_gib')} GiB {m.get('mem_type') or ''} "
                    f"{m.get('speed_mts') or ''} MT/s".strip()
                    for m in modules
                )
                parts.append(f"- **Populated DIMMs:** {dimm_desc}")
        else:
            parts.append(f"- **Slots & Upgradeability:** Unconfirmed — {data.get('upgrade_notes')}")
        return "\n".join(parts)

    def _format_gpu(self, data: dict[str, Any]) -> str:
        if data.get("collection_status") == "unavailable":
            return self._format_unavailable("GPU", data)
        gpus = data.get("gpus", [])
        if not gpus:
            return (
                f"**GPU** (`{data.get('collection_status')}`): No PCI VGA/3D/Display controllers were reported by `lspci`."
            )
        parts = [f"**GPU** (source: `{', '.join(data.get('source', []))}`):"]
        for g in gpus:
            drv = f" — driver: `{g['kernel_driver']}`" if g.get("kernel_driver") else ""
            parts.append(f"- [{g.get('pci_slot', '?')}] **{g.get('model') or 'Unknown GPU'}**{drv}")
        return "\n".join(parts)

    def _format_storage(self, data: dict[str, Any]) -> str:
        if data.get("collection_status") == "unavailable":
            return self._format_unavailable("Storage", data)
        devices = data.get("devices", [])
        if not devices:
            return f"**Storage** (`{data.get('collection_status')}`): No physical block disks detected."
        parts = [f"**Storage** (source: `{', '.join(data.get('source', []))}`):"]
        for d in devices:
            nvme_txt = (
                f"NVMe confirmed ({d.get('nvme_evidence')})"
                if d.get("nvme_confirmed")
                else f"NVMe not confirmed (transport: {d.get('transport') or 'unknown'})"
            )
            parts.append(
                f"- **`{d.get('path') or d.get('name')}`** ({d.get('model') or 'Unknown model'}): "
                f"{d.get('size_gib', '?')} GiB, detected type: **{d.get('media_type', 'unknown')}**, {nvme_txt}"
            )
        return "\n".join(parts)

    def _format_motherboard(self, data: dict[str, Any]) -> str:
        if data.get("collection_status") == "unavailable":
            return self._format_unavailable("Motherboard", data)
        parts = [f"**Motherboard & BIOS** (source: `{', '.join(data.get('source', []))}`):"]
        if data.get("board_vendor") or data.get("board_name"):
            parts.append(
                f"- **Board:** {data.get('board_vendor') or ''} {data.get('board_name') or 'unknown'}".strip()
            )
        if data.get("sys_vendor") or data.get("product_name"):
            parts.append(
                f"- **System / Laptop Model:** {data.get('sys_vendor') or ''} {data.get('product_name') or ''}".strip()
            )
        if data.get("bios_vendor") or data.get("bios_version"):
            parts.append(
                f"- **BIOS:** {data.get('bios_vendor') or ''} {data.get('bios_version') or ''} "
                f"({data.get('bios_date') or 'date unknown'})".strip()
            )
        if data.get("warnings"):
            parts.append(f"- **Note:** {' '.join(data['warnings'])}")
        return "\n".join(parts)

    def _format_os(self, data: dict[str, Any]) -> str:
        parts = [f"**OS & Kernel** (source: `{', '.join(data.get('source', []))}`):"]
        parts.append(f"- **OS:** {data.get('distro_pretty_name') or data.get('os_name')}")
        if data.get("kernel_release"):
            parts.append(f"- **Kernel:** {data['kernel_release']} ({data.get('architecture') or 'unknown'})")
        if data.get("is_wsl"):
            parts.append(f"- **WSL2 Notice:** {data.get('wsl_notes')}")
        return "\n".join(parts)
