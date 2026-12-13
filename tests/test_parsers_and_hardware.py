"""Tests for Linux hardware output parsers and inspection engine edge cases."""

from backend.hardware.inspector import HardwareInspector
from backend.hardware.parsers import (
    detect_wsl,
    parse_dmidecode_memory,
    parse_free_bytes,
    parse_lsblk_json,
    parse_lscpu_json,
    parse_lspci_nnk,
    parse_proc_meminfo,
)
from backend.security.executor import CommandResult
from tests.conftest import (
    SAMPLE_DMIDECODE_MEMORY,
    SAMPLE_FREE_B,
    SAMPLE_LSBLK_JSON,
    SAMPLE_LSCPU_JSON,
    SAMPLE_LSPCI_NNK,
    SAMPLE_PROC_CPUINFO,
    SAMPLE_PROC_MEMINFO,
)


class FakeExecutor:
    """Deterministic mock for SafeCommandExecutor."""

    def __init__(self, responses: dict[str, CommandResult]) -> None:
        self.responses = responses

    def run(self, command: str, args: list[str] | None = None) -> CommandResult:
        key = f"{command} {' '.join(args or [])}".strip()
        if key in self.responses:
            return self.responses[key]
        if command in self.responses:
            return self.responses[command]
        return CommandResult(
            command=command,
            args=args or [],
            resolved_path=None,
            returncode=None,
            stdout="",
            stderr="",
            available=False,
            error=f"Utility '{command}' is not installed.",
        )


class FakeFileReader:
    """Deterministic mock for SafeFileReader."""

    def __init__(self, files: dict[str, str] | None = None, dirs: dict[str, list[str]] | None = None) -> None:
        self.files = files or {}
        self.dirs = dirs or {}

    def read_text(self, path: str) -> tuple[str | None, str | None]:
        if path in self.files:
            return self.files[path], None
        return None, f"Path does not exist: {path}"

    def list_dir(self, path: str) -> tuple[list[str], str | None]:
        if path in self.dirs:
            return self.dirs[path], None
        return [], f"Directory does not exist: {path}"


def test_cpu_parsing_lscpu_and_proc_fallback(linux_platform):
    parsed = parse_lscpu_json(SAMPLE_LSCPU_JSON)
    assert parsed["model_name"] == "AMD Ryzen 7 7840HS w/ Radeon 780M Graphics"
    assert parsed["physical_cores"] == 8
    assert parsed["logical_cores"] == 16
    assert parsed["max_clock_mhz"] == 5137.0

    # When lscpu is missing, /proc/cpuinfo fallback still works
    inspector = HardwareInspector(
        executor=FakeExecutor({}),
        file_reader=FakeFileReader({"/proc/cpuinfo": SAMPLE_PROC_CPUINFO}),
        demo_mode=False,
    )
    cpu = inspector.get_cpu_info()
    assert cpu.collection_status == "ok"
    assert cpu.model_name == "Intel(R) Core(TM) i7-13700H"
    assert cpu.physical_cores == 2
    assert cpu.logical_cores == 2
    assert "/proc/cpuinfo" in cpu.source


def test_memory_parsing_installed_vs_available_and_slots(linux_platform):
    mem_proc = parse_proc_meminfo(SAMPLE_PROC_MEMINFO)
    assert mem_proc["total_visible_ram_bytes"] == 16000000 * 1024
    assert mem_proc["available_ram_bytes"] == 10000000 * 1024

    mem_free = parse_free_bytes(SAMPLE_FREE_B)
    assert mem_free["total_visible_ram_bytes"] == 16384000000
    assert mem_free["available_ram_bytes"] == 10240000000

    dmi = parse_dmidecode_memory(SAMPLE_DMIDECODE_MEMORY)
    assert dmi["total_slots"] == 2
    assert dmi["occupied_slots"] == 1
    assert dmi["free_slots"] == 1
    assert dmi["max_supported_ram_bytes"] == 64 * (1024**3)
    assert dmi["installed_physical_ram_bytes"] == 16 * (1024**3)


def test_memory_permission_denied_does_not_invent_slots(linux_platform):
    executor = FakeExecutor(
        {
            "free -b": CommandResult("free", ["-b"], "/usr/bin/free", 0, SAMPLE_FREE_B, "", True),
            "dmidecode -t memory": CommandResult(
                "dmidecode",
                ["-t", "memory"],
                "/usr/sbin/dmidecode",
                1,
                "",
                "/dev/mem: Permission denied",
                True,
                permission_denied=True,
                error="/dev/mem: Permission denied",
            ),
        }
    )
    reader = FakeFileReader({"/proc/meminfo": SAMPLE_PROC_MEMINFO})
    inspector = HardwareInspector(executor=executor, file_reader=reader, demo_mode=False)

    mem = inspector.get_memory_info()
    assert mem.collection_status == "partial"
    assert mem.total_visible_ram_gib is not None
    assert mem.available_ram_gib is not None
    # Must NOT invent physical slot counts or max capacity when dmidecode failed
    assert mem.installed_physical_ram_bytes is None
    assert mem.total_slots is None
    assert mem.occupied_slots is None
    assert mem.free_slots is None
    assert mem.max_supported_ram_bytes is None
    assert mem.upgrade_assessment_status == "insufficient_evidence"
    assert "root" in mem.upgrade_notes.lower()


def test_gpu_detection_lspci(linux_platform):
    gpus, nvme_ctrl = parse_lspci_nnk(SAMPLE_LSPCI_NNK)
    assert len(gpus) == 2
    assert gpus[0].kernel_driver == "nvidia"
    assert "RTX 4060" in (gpus[0].model or "")
    assert gpus[1].kernel_driver == "amdgpu"
    assert len(nvme_ctrl) == 1

    inspector = HardwareInspector(
        executor=FakeExecutor(
            {
                "lspci -nnk": CommandResult(
                    "lspci", ["-nnk"], "/usr/bin/lspci", 0, SAMPLE_LSPCI_NNK, "", True
                )
            }
        ),
        file_reader=FakeFileReader(),
        demo_mode=False,
    )
    gpu_info = inspector.get_gpu_info()
    assert gpu_info.collection_status == "ok"
    assert gpu_info.gpu_count == 2


def test_storage_parsing_distinguishes_ssd_vs_confirmed_nvme(linux_platform):
    devices = parse_lsblk_json(SAMPLE_LSBLK_JSON)
    assert len(devices) == 2
    nvme_dev, sata_dev = devices[0], devices[1]
    assert nvme_dev.media_type == "SSD"
    assert nvme_dev.nvme_confirmed is True
    assert "/" in nvme_dev.mountpoints

    assert sata_dev.media_type == "SSD"
    assert sata_dev.transport == "sata"
    assert sata_dev.nvme_confirmed is False

    inspector = HardwareInspector(
        executor=FakeExecutor(
            {
                "lsblk -J -b -o NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM,MOUNTPOINTS": CommandResult(
                    "lsblk",
                    ["-J", "-b", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM,MOUNTPOINTS"],
                    "/usr/bin/lsblk",
                    0,
                    SAMPLE_LSBLK_JSON,
                    "",
                    True,
                ),
                "lspci -nnk": CommandResult(
                    "lspci", ["-nnk"], "/usr/bin/lspci", 0, SAMPLE_LSPCI_NNK, "", True
                ),
            }
        ),
        file_reader=FakeFileReader(dirs={"/sys/block": ["nvme0n1", "sda"]}),
        demo_mode=False,
    )
    storage = inspector.get_storage_info()
    assert storage.collection_status == "ok"
    assert storage.disk_count == 2
    assert storage.has_nvme_confirmed is True


def test_motherboard_sysfs_fallback_without_dmidecode(linux_platform):
    executor = FakeExecutor(
        {
            "dmidecode -t baseboard": CommandResult(
                "dmidecode",
                ["-t", "baseboard"],
                "/usr/sbin/dmidecode",
                1,
                "",
                "Permission denied",
                True,
                permission_denied=True,
                error="Permission denied",
            )
        }
    )
    reader = FakeFileReader(
        {
            "/sys/class/dmi/id/board_vendor": "LENOVO\n",
            "/sys/class/dmi/id/board_name": "LNVNB161216\n",
            "/sys/class/dmi/id/bios_version": "M3CN42WW\n",
        }
    )
    inspector = HardwareInspector(executor=executor, file_reader=reader, demo_mode=False)
    mobo = inspector.get_motherboard_info()
    assert mobo.collection_status == "ok"
    assert mobo.sysfs_dmi_used is True
    assert mobo.dmidecode_used is False
    assert mobo.board_name == "LNVNB161216"


def test_missing_utilities_and_unavailable_hardware(linux_platform):
    inspector = HardwareInspector(
        executor=FakeExecutor({}),
        file_reader=FakeFileReader(),
        demo_mode=False,
    )
    cpu = inspector.get_cpu_info()
    gpu = inspector.get_gpu_info()
    storage = inspector.get_storage_info()
    assert cpu.collection_status == "unavailable"
    assert cpu.model_name is None
    assert gpu.collection_status == "unavailable"
    assert gpu.gpu_count == 0
    assert storage.collection_status == "unavailable"
    assert storage.disk_count == 0


def test_wsl_detection():
    is_wsl, note = detect_wsl(
        "Linux version 5.15.153.1-microsoft-standard-WSL2",
        "5.15.153.1-microsoft-standard-WSL2",
    )
    assert is_wsl is True
    assert note is not None and "WSL2" in note
