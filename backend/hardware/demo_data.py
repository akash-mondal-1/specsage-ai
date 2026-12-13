"""Explicitly labeled simulated Linux hardware dataset for non-Linux demo previews.

Never returned unless SPECSAGE_DEMO_MODE=true or demo_mode=True is explicitly requested.
"""

from datetime import UTC, datetime

from backend.schemas.hardware import (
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


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def get_simulated_os_info() -> OsInfo:
    return OsInfo(
        source=["simulated:/etc/os-release", "simulated:uname"],
        collection_status="simulated",
        simulated=True,
        collected_at=_now_iso(),
        warnings=["[SIMULATED DEMO DATA] Not collected from live hardware."],
        os_name="Linux",
        distro_pretty_name="Ubuntu 24.04.1 LTS (Simulated Demo)",
        distro_id="ubuntu",
        distro_version="24.04",
        kernel_release="6.8.0-49-generic",
        kernel_version="#49-Ubuntu SMP PREEMPT_DYNAMIC",
        architecture="x86_64",
        hostname="specsage-demo-laptop",
        is_linux=True,
        is_wsl=False,
    )


def get_simulated_cpu_info() -> CpuInfo:
    return CpuInfo(
        source=["simulated:lscpu", "simulated:/proc/cpuinfo"],
        collection_status="simulated",
        simulated=True,
        collected_at=_now_iso(),
        warnings=["[SIMULATED DEMO DATA] Not collected from live hardware."],
        model_name="AMD Ryzen 7 7840HS w/ Radeon 780M Graphics",
        vendor="AuthenticAMD",
        architecture="x86_64",
        physical_cores=8,
        logical_cores=16,
        sockets=1,
        threads_per_core=2,
        max_clock_mhz=5137.0,
        min_clock_mhz=400.0,
        current_clock_mhz=3800.0,
        l1d_cache="256 KiB (8 instances)",
        l1i_cache="256 KiB (8 instances)",
        l2_cache="8 MiB (8 instances)",
        l3_cache="16 MiB (1 instance)",
        virtualization="AMD-V",
        flags_sample=["avx", "avx2", "avx512f", "aes", "svm", "sse4_2"],
    )


def get_simulated_memory_info() -> MemoryInfo:
    gib = 1024**3
    return MemoryInfo(
        source=["simulated:/proc/meminfo", "simulated:free", "simulated:dmidecode"],
        collection_status="simulated",
        simulated=True,
        collected_at=_now_iso(),
        warnings=["[SIMULATED DEMO DATA] Not collected from live hardware."],
        installed_physical_ram_bytes=16 * gib,
        installed_physical_ram_gib=16.0,
        total_visible_ram_bytes=int(15.2 * gib),
        total_visible_ram_gib=15.2,
        available_ram_bytes=int(9.8 * gib),
        available_ram_gib=9.8,
        free_ram_bytes=int(4.1 * gib),
        free_ram_gib=4.1,
        used_ram_bytes=int(5.4 * gib),
        used_ram_gib=5.4,
        swap_total_bytes=4 * gib,
        swap_total_gib=4.0,
        swap_free_bytes=4 * gib,
        swap_free_gib=4.0,
        total_slots=2,
        occupied_slots=1,
        free_slots=1,
        max_supported_ram_bytes=64 * gib,
        max_supported_ram_gib=64.0,
        upgrade_assessment_status="confirmed",
        upgrade_notes="1 of 2 SO-DIMM slots occupied (16 GiB DDR5-5600); 1 slot free, up to 64 GiB supported.",
        modules=[
            MemoryModule(
                locator="DIMM 0",
                bank_locator="P0 CHANNEL A",
                populated=True,
                size_bytes=16 * gib,
                size_gib=16.0,
                mem_type="DDR5",
                speed_mts=5600,
                manufacturer="Micron Technology",
                form_factor="SODIMM",
            ),
            MemoryModule(
                locator="DIMM 1",
                bank_locator="P0 CHANNEL B",
                populated=False,
                size_bytes=None,
                size_gib=None,
                mem_type=None,
                speed_mts=None,
                manufacturer=None,
                form_factor="SODIMM",
            ),
        ],
    )


def get_simulated_gpu_info() -> GpuInfo:
    return GpuInfo(
        source=["simulated:lspci"],
        collection_status="simulated",
        simulated=True,
        collected_at=_now_iso(),
        warnings=["[SIMULATED DEMO DATA] Not collected from live hardware."],
        gpu_count=2,
        gpus=[
            GpuDevice(
                pci_slot="01:00.0",
                device_class="3D controller",
                vendor="NVIDIA Corporation",
                model="NVIDIA Corporation AD107M [GeForce RTX 4060 Max-Q / Mobile] [10de:28e0]",
                subsystem="Lenovo Device [17aa:3c12]",
                kernel_driver="nvidia",
            ),
            GpuDevice(
                pci_slot="05:00.0",
                device_class="VGA compatible controller",
                vendor="Advanced Micro Devices, Inc. [AMD/ATI]",
                model="AMD/ATI Phoenix1 [Radeon 780M] [1002:15bf]",
                subsystem="Lenovo Device [17aa:3805]",
                kernel_driver="amdgpu",
            ),
        ],
    )


def get_simulated_storage_info() -> StorageInfo:
    gib = 1024**3
    return StorageInfo(
        source=["simulated:lsblk", "simulated:lspci"],
        collection_status="simulated",
        simulated=True,
        collected_at=_now_iso(),
        warnings=["[SIMULATED DEMO DATA] Not collected from live hardware."],
        disk_count=1,
        has_nvme_confirmed=True,
        nvme_pci_controllers=["02:00.0 Samsung Electronics Co Ltd NVMe SSD Controller PM9A1"],
        devices=[
            StorageDevice(
                name="nvme0n1",
                path="/dev/nvme0n1",
                model="SAMSUNG MZVL21T0HCLR-00BL2",
                size_bytes=953 * gib,
                size_gib=953.0,
                device_type="disk",
                media_type="SSD",
                transport="nvme",
                nvme_confirmed=True,
                nvme_evidence="lsblk TRAN=nvme & NVMe namespace /dev/nvme0n1",
                rotational=False,
                removable=False,
                mountpoints=["/", "/boot/efi"],
            )
        ],
    )


def get_simulated_motherboard_info() -> MotherboardInfo:
    return MotherboardInfo(
        source=["simulated:/sys/class/dmi/id/", "simulated:dmidecode"],
        collection_status="simulated",
        simulated=True,
        collected_at=_now_iso(),
        warnings=["[SIMULATED DEMO DATA] Not collected from live hardware."],
        sys_vendor="LENOVO",
        product_name="82Y9 (Legion Slim 5)",
        product_version="Legion Slim 5 16APH8",
        board_vendor="LENOVO",
        board_name="LNVNB161216",
        board_version="SDK0T76461 WIN",
        bios_vendor="LENOVO",
        bios_version="M3CN42WW",
        bios_date="07/12/2024",
        chassis_type="Notebook",
        dmidecode_used=True,
        sysfs_dmi_used=True,
    )


def get_simulated_system_overview() -> SystemOverview:
    return SystemOverview(
        source=["simulated:all"],
        collection_status="simulated",
        simulated=True,
        collected_at=_now_iso(),
        warnings=["[SIMULATED DEMO DATA] Not collected from live hardware."],
        os=get_simulated_os_info(),
        cpu=get_simulated_cpu_info(),
        memory=get_simulated_memory_info(),
        gpu=get_simulated_gpu_info(),
        storage=get_simulated_storage_info(),
        motherboard=get_simulated_motherboard_info(),
    )
