"""Hardware inspection Pydantic schemas."""

from typing import Literal

from pydantic import BaseModel, Field

CollectionStatus = Literal[
    "ok",
    "partial",
    "unavailable",
    "permission_denied",
    "simulated",
]


class InspectionMeta(BaseModel):
    """Common provenance and status metadata returned by every inspection tool."""

    source: list[str] = Field(default_factory=list)
    collection_status: CollectionStatus = "unavailable"
    simulated: bool = False
    collected_at: str = ""
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CpuInfo(InspectionMeta):
    """Structured CPU specification and runtime capabilities."""

    model_name: str | None = None
    vendor: str | None = None
    architecture: str | None = None
    physical_cores: int | None = None
    logical_cores: int | None = None
    sockets: int | None = None
    threads_per_core: int | None = None
    base_clock_mhz: float | None = None
    max_clock_mhz: float | None = None
    min_clock_mhz: float | None = None
    current_clock_mhz: float | None = None
    l1d_cache: str | None = None
    l1i_cache: str | None = None
    l2_cache: str | None = None
    l3_cache: str | None = None
    virtualization: str | None = None
    flags_sample: list[str] = Field(default_factory=list)


class MemoryModule(BaseModel):
    """Individual physical memory DIMM/module parsed from SMBIOS/dmidecode."""

    locator: str | None = None
    bank_locator: str | None = None
    populated: bool = False
    size_bytes: int | None = None
    size_gib: float | None = None
    mem_type: str | None = None
    speed_mts: int | None = None
    manufacturer: str | None = None
    form_factor: str | None = None


class MemoryInfo(InspectionMeta):
    """Structured RAM telemetry distinguishing installed vs kernel-visible vs available RAM."""

    # Physical DIMM sum from dmidecode (None unless SMBIOS memory devices were reliably read)
    installed_physical_ram_bytes: int | None = None
    installed_physical_ram_gib: float | None = None

    # Kernel-visible memory from /proc/meminfo or free
    total_visible_ram_bytes: int | None = None
    total_visible_ram_gib: float | None = None
    available_ram_bytes: int | None = None
    available_ram_gib: float | None = None
    free_ram_bytes: int | None = None
    free_ram_gib: float | None = None
    used_ram_bytes: int | None = None
    used_ram_gib: float | None = None

    # Swap
    swap_total_bytes: int | None = None
    swap_total_gib: float | None = None
    swap_free_bytes: int | None = None
    swap_free_gib: float | None = None

    # Slots & upgradeability (only populated when reliable evidence exists)
    total_slots: int | None = None
    occupied_slots: int | None = None
    free_slots: int | None = None
    max_supported_ram_bytes: int | None = None
    max_supported_ram_gib: float | None = None
    upgrade_assessment_status: Literal[
        "confirmed",
        "insufficient_evidence",
        "not_applicable",
    ] = "insufficient_evidence"
    upgrade_notes: str = (
        "RAM slot count and maximum supported capacity require SMBIOS/dmidecode evidence."
    )
    modules: list[MemoryModule] = Field(default_factory=list)


class GpuDevice(BaseModel):
    """Detected GPU or display controller."""

    pci_slot: str | None = None
    device_class: str | None = None
    vendor: str | None = None
    model: str | None = None
    subsystem: str | None = None
    kernel_driver: str | None = None


class GpuInfo(InspectionMeta):
    """Structured GPU inspection output."""

    gpu_count: int = 0
    gpus: list[GpuDevice] = Field(default_factory=list)


class StorageDevice(BaseModel):
    """Detected block storage device with explicit SSD/HDD vs NVMe confirmation."""

    name: str
    path: str | None = None
    model: str | None = None
    size_bytes: int | None = None
    size_gib: float | None = None
    device_type: str | None = None
    media_type: Literal["SSD", "HDD", "Removable", "Virtual", "unknown"] = "unknown"
    transport: str | None = None
    nvme_confirmed: bool = False
    nvme_evidence: str | None = None
    rotational: bool | None = None
    removable: bool | None = None
    mountpoints: list[str] = Field(default_factory=list)


class StorageInfo(InspectionMeta):
    """Structured storage inspection output."""

    disk_count: int = 0
    has_nvme_confirmed: bool = False
    nvme_pci_controllers: list[str] = Field(default_factory=list)
    devices: list[StorageDevice] = Field(default_factory=list)


class MotherboardInfo(InspectionMeta):
    """Structured motherboard, system, and BIOS information."""

    sys_vendor: str | None = None
    product_name: str | None = None
    product_version: str | None = None
    board_vendor: str | None = None
    board_name: str | None = None
    board_version: str | None = None
    bios_vendor: str | None = None
    bios_version: str | None = None
    bios_date: str | None = None
    chassis_type: str | None = None
    dmidecode_used: bool = False
    sysfs_dmi_used: bool = False


class OsInfo(InspectionMeta):
    """Operating system and kernel details."""

    os_name: str | None = None
    distro_pretty_name: str | None = None
    distro_id: str | None = None
    distro_version: str | None = None
    kernel_release: str | None = None
    kernel_version: str | None = None
    architecture: str | None = None
    hostname: str | None = None
    is_linux: bool = False
    is_wsl: bool = False
    wsl_notes: str | None = None


class SystemOverview(InspectionMeta):
    """Aggregated hardware and OS overview."""

    os: OsInfo
    cpu: CpuInfo
    memory: MemoryInfo
    gpu: GpuInfo
    storage: StorageInfo
    motherboard: MotherboardInfo
