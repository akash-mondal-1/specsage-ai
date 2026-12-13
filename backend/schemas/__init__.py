"""Pydantic schemas for SpecSage AI."""

from backend.schemas.chat import ChatRequest, ChatResponse, ToolExecutionRecord
from backend.schemas.hardware import (
    CollectionStatus,
    CpuInfo,
    GpuDevice,
    GpuInfo,
    MemoryInfo,
    MemoryModule,
    MotherboardInfo,
    OsInfo,
    StorageDevice,
    StorageInfo,
    SystemOverview,
)
from backend.schemas.system import CapabilitiesReport, HealthResponse, PathStatus, UtilityStatus

__all__ = [
    "CollectionStatus",
    "CpuInfo",
    "GpuDevice",
    "GpuInfo",
    "MemoryInfo",
    "MemoryModule",
    "MotherboardInfo",
    "OsInfo",
    "StorageDevice",
    "StorageInfo",
    "SystemOverview",
    "ChatRequest",
    "ChatResponse",
    "ToolExecutionRecord",
    "CapabilitiesReport",
    "HealthResponse",
    "PathStatus",
    "UtilityStatus",
]
