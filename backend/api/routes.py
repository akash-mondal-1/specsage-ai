"""REST API endpoints for hardware inspection, AI chat, and system capabilities."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.ai.orchestrator import AIOrchestrator
from backend.core.config import get_settings
from backend.hardware.inspector import HardwareInspector
from backend.schemas.chat import ChatRequest, ChatResponse
from backend.schemas.hardware import (
    CpuInfo,
    GpuInfo,
    MemoryInfo,
    MotherboardInfo,
    OsInfo,
    StorageInfo,
    SystemOverview,
)
from backend.schemas.system import CapabilitiesReport, HealthResponse
from backend.security.policy import SecurityViolationError

router = APIRouter()


def get_inspector(request: Request) -> HardwareInspector:
    return request.app.state.inspector


def get_orchestrator(request: Request) -> AIOrchestrator:
    return request.app.state.orchestrator


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(
    inspector: HardwareInspector = Depends(get_inspector),
    orchestrator: AIOrchestrator = Depends(get_orchestrator),
) -> HealthResponse:
    """Return service health, host OS context, and Ollama readiness."""
    settings = get_settings()
    os_info = inspector.get_os_info(demo_mode=False)
    ollama_status = await orchestrator.ollama.get_status()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        host_os=os_info.os_name or "unknown",
        is_linux=os_info.is_linux,
        is_wsl=os_info.is_wsl,
        demo_mode=settings.specsage_demo_mode,
        ollama_available=ollama_status.available,
        ollama_model=settings.ollama_model,
    )


@router.get("/api/v1/hardware/overview", response_model=SystemOverview, tags=["Hardware"])
async def hardware_overview(
    demo: bool | None = Query(default=None, description="Explicitly preview simulated Linux data when true."),
    inspector: HardwareInspector = Depends(get_inspector),
) -> SystemOverview:
    """Return full aggregated hardware & OS inspection snapshot."""
    return inspector.get_system_overview(demo_mode=demo)


@router.get("/api/v1/hardware/os", response_model=OsInfo, tags=["Hardware"])
async def hardware_os(
    demo: bool | None = Query(default=None),
    inspector: HardwareInspector = Depends(get_inspector),
) -> OsInfo:
    """Return OS, distribution, kernel, and WSL2 detection info."""
    return inspector.get_os_info(demo_mode=demo)


@router.get("/api/v1/hardware/cpu", response_model=CpuInfo, tags=["Hardware"])
async def hardware_cpu(
    demo: bool | None = Query(default=None),
    inspector: HardwareInspector = Depends(get_inspector),
) -> CpuInfo:
    """Return structured CPU specification and runtime capabilities."""
    return inspector.get_cpu_info(demo_mode=demo)


@router.get("/api/v1/hardware/memory", response_model=MemoryInfo, tags=["Hardware"])
async def hardware_memory(
    demo: bool | None = Query(default=None),
    inspector: HardwareInspector = Depends(get_inspector),
) -> MemoryInfo:
    """Return RAM capacity, availability, slots, and upgradeability evidence."""
    return inspector.get_memory_info(demo_mode=demo)


@router.get("/api/v1/hardware/gpu", response_model=GpuInfo, tags=["Hardware"])
async def hardware_gpu(
    demo: bool | None = Query(default=None),
    inspector: HardwareInspector = Depends(get_inspector),
) -> GpuInfo:
    """Return detected GPU and display controller information."""
    return inspector.get_gpu_info(demo_mode=demo)


@router.get("/api/v1/hardware/storage", response_model=StorageInfo, tags=["Hardware"])
async def hardware_storage(
    demo: bool | None = Query(default=None),
    inspector: HardwareInspector = Depends(get_inspector),
) -> StorageInfo:
    """Return block storage devices with SSD/HDD and NVMe confirmation status."""
    return inspector.get_storage_info(demo_mode=demo)


@router.get("/api/v1/hardware/motherboard", response_model=MotherboardInfo, tags=["Hardware"])
async def hardware_motherboard(
    demo: bool | None = Query(default=None),
    inspector: HardwareInspector = Depends(get_inspector),
) -> MotherboardInfo:
    """Return motherboard, system vendor, and BIOS information."""
    return inspector.get_motherboard_info(demo_mode=demo)


@router.get("/api/v1/system/capabilities", response_model=CapabilitiesReport, tags=["System"])
async def system_capabilities(
    inspector: HardwareInspector = Depends(get_inspector),
    orchestrator: AIOrchestrator = Depends(get_orchestrator),
) -> CapabilitiesReport:
    """Return availability of Linux inspection tools, procfs/sysfs paths, and Ollama."""
    settings = get_settings()
    os_info = inspector.get_os_info(demo_mode=False)
    utilities, paths = inspector.probe_utilities_and_paths()
    ollama_status = await orchestrator.ollama.get_status()
    return CapabilitiesReport(
        host_os=os_info.os_name or "unknown",
        is_linux=os_info.is_linux,
        is_wsl=os_info.is_wsl,
        wsl_notes=os_info.wsl_notes,
        demo_mode=settings.specsage_demo_mode,
        last_scan_at=inspector.last_scan_at,
        utilities=utilities,
        paths=paths,
        ollama=ollama_status,
    )


@router.post("/api/v1/chat", response_model=ChatResponse, tags=["AI Chat"])
async def chat_endpoint(
    payload: ChatRequest,
    orchestrator: AIOrchestrator = Depends(get_orchestrator),
) -> ChatResponse:
    """Answer a natural-language hardware question using verified inspection tools."""
    try:
        return await orchestrator.handle_chat(payload)
    except SecurityViolationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Orchestration error: {exc}") from exc


@router.delete("/api/v1/chat/{session_id}", tags=["AI Chat"])
async def clear_chat_session(
    session_id: str,
    orchestrator: AIOrchestrator = Depends(get_orchestrator),
) -> dict[str, bool | str]:
    """Clear conversation history and cached hardware state for a session."""
    cleared = orchestrator.session_store.clear_session(session_id)
    return {"session_id": session_id, "cleared": cleared}
