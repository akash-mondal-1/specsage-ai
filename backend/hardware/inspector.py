"""Linux hardware inspection engine built on allowlisted read-only tools."""

import json
import os
import platform
import shutil
from datetime import UTC, datetime
from typing import Any

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.hardware import demo_data
from backend.hardware.parsers import (
    bytes_to_gib,
    detect_wsl,
    parse_dmidecode_kv,
    parse_dmidecode_memory,
    parse_free_bytes,
    parse_lsblk_json,
    parse_lscpu_json,
    parse_lscpu_text,
    parse_lspci_nnk,
    parse_lspci_vmm_gpus,
    parse_os_release,
    parse_proc_cpuinfo,
    parse_proc_meminfo,
)
from backend.schemas.hardware import (
    CollectionStatus,
    CpuInfo,
    GpuInfo,
    MemoryInfo,
    MotherboardInfo,
    OsInfo,
    StorageDevice,
    StorageInfo,
    SystemOverview,
)
from backend.schemas.system import PathStatus, UtilityStatus
from backend.security.executor import SafeCommandExecutor, SafeFileReader
from backend.security.policy import ALLOWED_COMMANDS
from backend.security.sanitizer import sanitize_untrusted_text

logger = get_logger(__name__)


class HardwareInspector:
    """Collects verified Linux hardware telemetry using strictly read-only interfaces."""

    def __init__(
        self,
        executor: SafeCommandExecutor | None = None,
        file_reader: SafeFileReader | None = None,
        demo_mode: bool | None = None,
    ) -> None:
        self.executor = executor or SafeCommandExecutor()
        self.file_reader = file_reader or SafeFileReader()
        settings = get_settings()
        self._demo_mode = settings.specsage_demo_mode if demo_mode is None else demo_mode
        self.last_scan_at: str | None = None

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(UTC).isoformat()

    def _is_demo(self, demo_override: bool | None = None) -> bool:
        return self._demo_mode if demo_override is None else demo_override

    @staticmethod
    def _is_linux_host() -> bool:
        return platform.system().lower() == "linux"

    # ------------------------------------------------------------------
    # OS Info
    # ------------------------------------------------------------------

    def get_os_info(self, demo_mode: bool | None = None) -> OsInfo:
        """Collect OS, distribution, kernel, and WSL2 detection telemetry."""
        if self._is_demo(demo_mode):
            self.last_scan_at = self._now_iso()
            return demo_data.get_simulated_os_info()

        sources: list[str] = []
        errors: list[str] = []
        warnings: list[str] = []
        is_linux = self._is_linux_host()

        uname_info = platform.uname()
        os_name = uname_info.system or platform.system()
        kernel_release = uname_info.release or None
        kernel_version = uname_info.version or None
        architecture = uname_info.machine or None
        hostname = sanitize_untrusted_text(uname_info.node or "") or None
        sources.append("platform.uname")

        distro_pretty: str | None = None
        distro_id: str | None = None
        distro_version: str | None = None
        proc_version: str | None = None
        is_wsl = False
        wsl_notes: str | None = None

        if is_linux:
            os_rel_text, os_rel_err = self.file_reader.read_text("/etc/os-release")
            if os_rel_text:
                sources.append("/etc/os-release")
                parsed_rel = parse_os_release(os_rel_text)
                distro_pretty = parsed_rel.get("PRETTY_NAME")
                distro_id = parsed_rel.get("ID")
                distro_version = parsed_rel.get("VERSION_ID")
            elif os_rel_err:
                warnings.append(os_rel_err)

            pv_text, _ = self.file_reader.read_text("/proc/version")
            if pv_text:
                sources.append("/proc/version")
                proc_version = pv_text.strip()

            is_wsl, wsl_notes = detect_wsl(proc_version, kernel_release)
            if is_wsl and wsl_notes:
                warnings.append(wsl_notes)
            status: CollectionStatus = "ok"
        else:
            warnings.append(
                f"Host OS is {os_name} (not Linux). Linux hardware utilities (/proc, /sys, lscpu, lsblk) are unavailable on this host."
            )
            status = "partial"

        self.last_scan_at = self._now_iso()
        return OsInfo(
            source=sources,
            collection_status=status,
            simulated=False,
            collected_at=self.last_scan_at,
            errors=errors,
            warnings=warnings,
            os_name=os_name,
            distro_pretty_name=distro_pretty or f"{os_name} {kernel_release or ''}".strip(),
            distro_id=distro_id,
            distro_version=distro_version,
            kernel_release=kernel_release,
            kernel_version=kernel_version,
            architecture=architecture,
            hostname=hostname,
            is_linux=is_linux,
            is_wsl=is_wsl,
            wsl_notes=wsl_notes,
        )

    # ------------------------------------------------------------------
    # CPU Info
    # ------------------------------------------------------------------

    def get_cpu_info(self, demo_mode: bool | None = None) -> CpuInfo:
        """Collect CPU model, topology, caches, and frequencies via lscpu & /proc/cpuinfo."""
        if self._is_demo(demo_mode):
            self.last_scan_at = self._now_iso()
            return demo_data.get_simulated_cpu_info()

        sources: list[str] = []
        errors: list[str] = []
        warnings: list[str] = []
        merged: dict[str, Any] = {}

        if not self._is_linux_host():
            self.last_scan_at = self._now_iso()
            return CpuInfo(
                source=[],
                collection_status="unavailable",
                simulated=False,
                collected_at=self.last_scan_at,
                errors=["Linux CPU inspection requires a Linux host (lscpu or /proc/cpuinfo)."],
            )

        # 1. Try `lscpu -J`, then fallback to plain `lscpu`
        res_json = self.executor.run("lscpu", ["-J"])
        if res_json.available and res_json.returncode == 0 and res_json.stdout.strip():
            try:
                merged.update({k: v for k, v in parse_lscpu_json(res_json.stdout).items() if v is not None})
                sources.append("lscpu -J")
            except (json.JSONDecodeError, KeyError, ValueError) as exc:
                warnings.append(f"Failed to parse lscpu JSON output: {exc}")
        elif res_json.available:
            res_txt = self.executor.run("lscpu", [])
            if res_txt.returncode == 0 and res_txt.stdout.strip():
                merged.update({k: v for k, v in parse_lscpu_text(res_txt.stdout).items() if v is not None})
                sources.append("lscpu")
            elif res_txt.error:
                errors.append(res_txt.error)
        elif res_json.error:
            warnings.append(res_json.error)

        # 2. Supplement or fallback with /proc/cpuinfo
        cpuinfo_raw, cpuinfo_err = self.file_reader.read_text("/proc/cpuinfo")
        if cpuinfo_raw:
            sources.append("/proc/cpuinfo")
            fallback = parse_proc_cpuinfo(cpuinfo_raw)
            for k, v in fallback.items():
                if merged.get(k) is None and v is not None:
                    merged[k] = v
        elif cpuinfo_err:
            errors.append(cpuinfo_err)

        status: CollectionStatus
        if sources and merged.get("model_name"):
            status = "ok"
        elif sources:
            status = "partial"
        else:
            status = "unavailable"

        self.last_scan_at = self._now_iso()
        return CpuInfo(
            source=sources,
            collection_status=status,
            simulated=False,
            collected_at=self.last_scan_at,
            errors=errors,
            warnings=warnings,
            **merged,
        )

    # ------------------------------------------------------------------
    # Memory Info
    # ------------------------------------------------------------------

    def get_memory_info(self, demo_mode: bool | None = None) -> MemoryInfo:
        """Collect RAM telemetry: installed DIMMs (dmidecode) vs visible/available RAM."""
        if self._is_demo(demo_mode):
            self.last_scan_at = self._now_iso()
            return demo_data.get_simulated_memory_info()

        sources: list[str] = []
        errors: list[str] = []
        warnings: list[str] = []

        if not self._is_linux_host():
            self.last_scan_at = self._now_iso()
            return MemoryInfo(
                source=[],
                collection_status="unavailable",
                simulated=False,
                collected_at=self.last_scan_at,
                errors=["Linux memory inspection requires a Linux host (/proc/meminfo, free, dmidecode)."],
                upgrade_assessment_status="not_applicable",
                upgrade_notes="Cannot inspect Linux memory on a non-Linux host.",
            )

        mem_values: dict[str, int | None] = {}

        # 1. /proc/meminfo (always readable by non-root on Linux)
        meminfo_raw, meminfo_err = self.file_reader.read_text("/proc/meminfo")
        if meminfo_raw:
            sources.append("/proc/meminfo")
            mem_values.update(parse_proc_meminfo(meminfo_raw))
        elif meminfo_err:
            errors.append(meminfo_err)

        # 2. `free -b` cross-check / fallback
        free_res = self.executor.run("free", ["-b"])
        if free_res.available and free_res.returncode == 0 and free_res.stdout.strip():
            sources.append("free -b")
            parsed_free = parse_free_bytes(free_res.stdout)
            for k, v in parsed_free.items():
                if mem_values.get(k) is None and v is not None:
                    mem_values[k] = v
        elif free_res.error:
            warnings.append(free_res.error)

        # 3. `dmidecode -t memory` for physical DIMMs, slots, and max supported capacity
        dmi_data: dict[str, Any] = {}
        dmi_res = self.executor.run("dmidecode", ["-t", "memory"])
        upgrade_status = "insufficient_evidence"
        upgrade_notes = (
            "RAM slot count and maximum supported capacity require SMBIOS/dmidecode data."
        )

        if not dmi_res.available:
            warnings.append("dmidecode is not installed; physical DIMM slot details are unavailable.")
            upgrade_notes = (
                "dmidecode is not installed, so occupied slots, free slots, and maximum supported RAM cannot be verified."
            )
        elif dmi_res.permission_denied:
            warnings.append(
                "dmidecode requires elevated privileges (root / CAP_SYS_RAWIO) to read SMBIOS memory tables; "
                "using non-root /proc/meminfo for kernel-visible and available RAM."
            )
            upgrade_notes = (
                "dmidecode permission denied (requires root privileges). Kernel-visible and available RAM were "
                "collected from /proc/meminfo, but physical slot count and max supported RAM cannot be confirmed."
            )
        elif dmi_res.returncode == 0 and dmi_res.stdout.strip():
            sources.append("dmidecode -t memory")
            dmi_data = parse_dmidecode_memory(dmi_res.stdout)
            if dmi_data.get("total_slots") is not None or dmi_data.get("max_supported_ram_bytes") is not None:
                upgrade_status = "confirmed"
                upgrade_notes = (
                    f"SMBIOS verified {dmi_data.get('occupied_slots')} of {dmi_data.get('total_slots')} "
                    f"slots occupied ({dmi_data.get('free_slots')} free)."
                )
            else:
                warnings.append("dmidecode ran but returned no Physical Memory Array / Memory Device records.")
                upgrade_notes = (
                    "dmidecode returned no SMBIOS memory device records (common inside VMs or WSL2)."
                )
        elif dmi_res.error:
            warnings.append(dmi_res.error)

        total_vis = mem_values.get("total_visible_ram_bytes")
        avail = mem_values.get("available_ram_bytes")
        free_b = mem_values.get("free_ram_bytes")
        used_b = mem_values.get("used_ram_bytes")
        swap_tot = mem_values.get("swap_total_bytes")
        swap_free = mem_values.get("swap_free_bytes")

        status: CollectionStatus
        if total_vis is not None and upgrade_status == "confirmed":
            status = "ok"
        elif total_vis is not None:
            status = "partial" if dmi_res.permission_denied else "ok"
        elif dmi_res.permission_denied:
            status = "permission_denied"
        else:
            status = "unavailable"

        self.last_scan_at = self._now_iso()
        return MemoryInfo(
            source=sources,
            collection_status=status,
            simulated=False,
            collected_at=self.last_scan_at,
            errors=errors,
            warnings=warnings,
            installed_physical_ram_bytes=dmi_data.get("installed_physical_ram_bytes"),
            installed_physical_ram_gib=bytes_to_gib(dmi_data.get("installed_physical_ram_bytes")),
            total_visible_ram_bytes=total_vis,
            total_visible_ram_gib=bytes_to_gib(total_vis),
            available_ram_bytes=avail,
            available_ram_gib=bytes_to_gib(avail),
            free_ram_bytes=free_b,
            free_ram_gib=bytes_to_gib(free_b),
            used_ram_bytes=used_b,
            used_ram_gib=bytes_to_gib(used_b),
            swap_total_bytes=swap_tot,
            swap_total_gib=bytes_to_gib(swap_tot),
            swap_free_bytes=swap_free,
            swap_free_gib=bytes_to_gib(swap_free),
            total_slots=dmi_data.get("total_slots"),
            occupied_slots=dmi_data.get("occupied_slots"),
            free_slots=dmi_data.get("free_slots"),
            max_supported_ram_bytes=dmi_data.get("max_supported_ram_bytes"),
            max_supported_ram_gib=bytes_to_gib(dmi_data.get("max_supported_ram_bytes")),
            upgrade_assessment_status=upgrade_status,
            upgrade_notes=upgrade_notes,
            modules=dmi_data.get("modules", []),
        )

    # ------------------------------------------------------------------
    # GPU Info
    # ------------------------------------------------------------------

    def get_gpu_info(self, demo_mode: bool | None = None) -> GpuInfo:
        """Detect display/GPU controllers using lspci."""
        if self._is_demo(demo_mode):
            self.last_scan_at = self._now_iso()
            return demo_data.get_simulated_gpu_info()

        sources: list[str] = []
        errors: list[str] = []
        warnings: list[str] = []
        gpus = []

        if not self._is_linux_host():
            self.last_scan_at = self._now_iso()
            return GpuInfo(
                source=[],
                collection_status="unavailable",
                simulated=False,
                collected_at=self.last_scan_at,
                errors=["Linux GPU inspection requires a Linux host (lspci)."],
            )

        res_nnk = self.executor.run("lspci", ["-nnk"])
        if res_nnk.available and res_nnk.returncode == 0 and res_nnk.stdout.strip():
            sources.append("lspci -nnk")
            gpus, _ = parse_lspci_nnk(res_nnk.stdout)
        else:
            if res_nnk.error:
                warnings.append(res_nnk.error)
            res_vmm = self.executor.run("lspci", ["-vmm", "-nn"])
            if res_vmm.available and res_vmm.returncode == 0 and res_vmm.stdout.strip():
                sources.append("lspci -vmm -nn")
                gpus = parse_lspci_vmm_gpus(res_vmm.stdout)
            elif res_vmm.error:
                errors.append(res_vmm.error)

        status: CollectionStatus
        if sources and gpus:
            status = "ok"
        elif sources:
            status = "partial"
            warnings.append("lspci succeeded but no PCI VGA/3D/Display controller was listed (common in WSL2/headless).")
        else:
            status = "unavailable"

        self.last_scan_at = self._now_iso()
        return GpuInfo(
            source=sources,
            collection_status=status,
            simulated=False,
            collected_at=self.last_scan_at,
            errors=errors,
            warnings=warnings,
            gpu_count=len(gpus),
            gpus=gpus,
        )

    # ------------------------------------------------------------------
    # Storage Info
    # ------------------------------------------------------------------

    def get_storage_info(self, demo_mode: bool | None = None) -> StorageInfo:
        """Inspect block storage devices, distinguishing SSD/HDD from confirmed NVMe."""
        if self._is_demo(demo_mode):
            self.last_scan_at = self._now_iso()
            return demo_data.get_simulated_storage_info()

        sources: list[str] = []
        errors: list[str] = []
        warnings: list[str] = []
        devices: list[StorageDevice] = []
        nvme_pci: list[str] = []

        if not self._is_linux_host():
            self.last_scan_at = self._now_iso()
            return StorageInfo(
                source=[],
                collection_status="unavailable",
                simulated=False,
                collected_at=self.last_scan_at,
                errors=["Linux storage inspection requires a Linux host (lsblk, /sys/block)."],
            )

        # 1. lsblk -J -b
        lsblk_res = self.executor.run(
            "lsblk", ["-J", "-b", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM,MOUNTPOINTS"]
        )
        if not (lsblk_res.available and lsblk_res.returncode == 0 and lsblk_res.stdout.strip()):
            # Older util-linux uses MOUNTPOINT singular
            lsblk_res = self.executor.run(
                "lsblk", ["-J", "-b", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM,MOUNTPOINT"]
            )

        if lsblk_res.available and lsblk_res.returncode == 0 and lsblk_res.stdout.strip():
            try:
                devices = parse_lsblk_json(lsblk_res.stdout)
                sources.append("lsblk -J -b")
            except (json.JSONDecodeError, ValueError) as exc:
                errors.append(f"Failed to parse lsblk JSON: {exc}")
        elif lsblk_res.error:
            warnings.append(lsblk_res.error)

        # 2. Cross-check /sys/block/ for rotational/size/model if lsblk missed anything or was missing
        sys_entries, sys_err = self.file_reader.list_dir("/sys/block")
        if sys_entries:
            sources.append("/sys/block/")
            if not devices:
                for dev_name in sys_entries:
                    if dev_name.startswith(("loop", "ram", "zram")):
                        continue
                    rota_txt, _ = self.file_reader.read_text(f"/sys/block/{dev_name}/queue/rotational")
                    size_txt, _ = self.file_reader.read_text(f"/sys/block/{dev_name}/size")
                    model_txt, _ = self.file_reader.read_text(f"/sys/block/{dev_name}/device/model")
                    rotational = None
                    if rota_txt and rota_txt.strip() in {"0", "1"}:
                        rotational = rota_txt.strip() == "1"
                    size_bytes = int(size_txt.strip()) * 512 if size_txt and size_txt.strip().isdigit() else None
                    nvme_confirmed = dev_name.startswith("nvme")
                    media_type = "SSD" if (rotational is False or nvme_confirmed) else ("HDD" if rotational else "unknown")
                    devices.append(
                        StorageDevice(
                            name=sanitize_untrusted_text(dev_name),
                            path=f"/dev/{dev_name}",
                            model=sanitize_untrusted_text(model_txt or "") or None,
                            size_bytes=size_bytes,
                            size_gib=bytes_to_gib(size_bytes),
                            device_type="disk",
                            media_type=media_type,
                            transport="nvme" if nvme_confirmed else None,
                            nvme_confirmed=nvme_confirmed,
                            nvme_evidence=(f"NVMe namespace /dev/{dev_name}" if nvme_confirmed else None),
                            rotational=rotational,
                        )
                    )
        elif sys_err and not devices:
            warnings.append(sys_err)

        # 3. Check lspci for NVMe host controllers as additional corroborating evidence
        lspci_res = self.executor.run("lspci", ["-nnk"])
        if lspci_res.available and lspci_res.returncode == 0 and lspci_res.stdout.strip():
            _, nvme_pci = parse_lspci_nnk(lspci_res.stdout)
            if nvme_pci:
                sources.append("lspci -nnk")

        has_nvme = any(d.nvme_confirmed for d in devices)
        status: CollectionStatus
        if devices:
            status = "ok"
        elif sources:
            status = "partial"
        else:
            status = "unavailable"

        self.last_scan_at = self._now_iso()
        return StorageInfo(
            source=sources,
            collection_status=status,
            simulated=False,
            collected_at=self.last_scan_at,
            errors=errors,
            warnings=warnings,
            disk_count=len(devices),
            has_nvme_confirmed=has_nvme,
            nvme_pci_controllers=nvme_pci,
            devices=devices,
        )

    # ------------------------------------------------------------------
    # Motherboard Info
    # ------------------------------------------------------------------

    def get_motherboard_info(self, demo_mode: bool | None = None) -> MotherboardInfo:
        """Collect motherboard/system/BIOS details using /sys/class/dmi/id/ and dmidecode."""
        if self._is_demo(demo_mode):
            self.last_scan_at = self._now_iso()
            return demo_data.get_simulated_motherboard_info()

        sources: list[str] = []
        errors: list[str] = []
        warnings: list[str] = []

        if not self._is_linux_host():
            self.last_scan_at = self._now_iso()
            return MotherboardInfo(
                source=[],
                collection_status="unavailable",
                simulated=False,
                collected_at=self.last_scan_at,
                errors=["Linux motherboard inspection requires a Linux host (/sys/class/dmi/id or dmidecode)."],
            )

        fields: dict[str, str | None] = {
            "sys_vendor": None,
            "product_name": None,
            "product_version": None,
            "board_vendor": None,
            "board_name": None,
            "board_version": None,
            "bios_vendor": None,
            "bios_version": None,
            "bios_date": None,
            "chassis_type": None,
        }

        # 1. Safe non-root sysfs DMI attributes first
        sysfs_map = {
            "sys_vendor": "/sys/class/dmi/id/sys_vendor",
            "product_name": "/sys/class/dmi/id/product_name",
            "product_version": "/sys/class/dmi/id/product_version",
            "board_vendor": "/sys/class/dmi/id/board_vendor",
            "board_name": "/sys/class/dmi/id/board_name",
            "board_version": "/sys/class/dmi/id/board_version",
            "bios_vendor": "/sys/class/dmi/id/bios_vendor",
            "bios_version": "/sys/class/dmi/id/bios_version",
            "bios_date": "/sys/class/dmi/id/bios_date",
        }
        sysfs_dmi_used = False
        for key, path in sysfs_map.items():
            txt, _ = self.file_reader.read_text(path)
            if txt:
                cleaned = sanitize_untrusted_text(txt)
                if cleaned and cleaned.lower() not in {"not specified", "to be filled by o.e.m."}:
                    fields[key] = cleaned
                    sysfs_dmi_used = True
        if sysfs_dmi_used:
            sources.append("/sys/class/dmi/id/")

        # 2. Supplement with dmidecode if available and permitted
        dmidecode_used = False
        dmi_board = self.executor.run("dmidecode", ["-t", "baseboard"])
        if dmi_board.available and dmi_board.returncode == 0 and dmi_board.stdout.strip():
            dmidecode_used = True
            sources.append("dmidecode -t baseboard")
            kv = parse_dmidecode_kv(dmi_board.stdout)
            fields["board_vendor"] = fields["board_vendor"] or kv.get("manufacturer")
            fields["board_name"] = fields["board_name"] or kv.get("product name")
            fields["board_version"] = fields["board_version"] or kv.get("version")

            dmi_sys = self.executor.run("dmidecode", ["-t", "system"])
            if dmi_sys.returncode == 0 and dmi_sys.stdout.strip():
                sources.append("dmidecode -t system")
                skv = parse_dmidecode_kv(dmi_sys.stdout)
                fields["sys_vendor"] = fields["sys_vendor"] or skv.get("manufacturer")
                fields["product_name"] = fields["product_name"] or skv.get("product name")
                fields["product_version"] = fields["product_version"] or skv.get("version")

            dmi_bios = self.executor.run("dmidecode", ["-t", "bios"])
            if dmi_bios.returncode == 0 and dmi_bios.stdout.strip():
                sources.append("dmidecode -t bios")
                bkv = parse_dmidecode_kv(dmi_bios.stdout)
                fields["bios_vendor"] = fields["bios_vendor"] or bkv.get("vendor")
                fields["bios_version"] = fields["bios_version"] or bkv.get("version")
                fields["bios_date"] = fields["bios_date"] or bkv.get("release date")
        elif dmi_board.permission_denied:
            warnings.append(
                "dmidecode requires root privileges; using non-root /sys/class/dmi/id/ attributes where available."
            )
        elif dmi_board.error:
            warnings.append(dmi_board.error)

        has_any = any(v is not None for v in fields.values())
        status: CollectionStatus
        if has_any and (fields["board_name"] or fields["product_name"]):
            status = "ok"
        elif has_any:
            status = "partial"
        elif dmi_board.permission_denied and not sysfs_dmi_used:
            status = "permission_denied"
            errors.append("Neither /sys/class/dmi/id/ nor dmidecode provided motherboard details.")
        else:
            status = "unavailable"
            warnings.append("No DMI/SMBIOS motherboard identifiers found (typical inside containers or WSL2).")

        self.last_scan_at = self._now_iso()
        return MotherboardInfo(
            source=sources,
            collection_status=status,
            simulated=False,
            collected_at=self.last_scan_at,
            errors=errors,
            warnings=warnings,
            dmidecode_used=dmidecode_used,
            sysfs_dmi_used=sysfs_dmi_used,
            **fields,
        )

    # ------------------------------------------------------------------
    # System Overview & Capabilities
    # ------------------------------------------------------------------

    def get_system_overview(self, demo_mode: bool | None = None) -> SystemOverview:
        """Collect complete overview across OS, CPU, RAM, GPU, storage, and motherboard."""
        if self._is_demo(demo_mode):
            self.last_scan_at = self._now_iso()
            return demo_data.get_simulated_system_overview()

        os_info = self.get_os_info(demo_mode=False)
        cpu = self.get_cpu_info(demo_mode=False)
        memory = self.get_memory_info(demo_mode=False)
        gpu = self.get_gpu_info(demo_mode=False)
        storage = self.get_storage_info(demo_mode=False)
        motherboard = self.get_motherboard_info(demo_mode=False)

        sub_statuses = [
            os_info.collection_status,
            cpu.collection_status,
            memory.collection_status,
            gpu.collection_status,
            storage.collection_status,
            motherboard.collection_status,
        ]
        if all(s == "ok" for s in sub_statuses):
            overall: CollectionStatus = "ok"
        elif any(s in {"ok", "partial"} for s in sub_statuses):
            overall = "partial"
        else:
            overall = "unavailable"

        sources = sorted(
            {
                src
                for part in (os_info, cpu, memory, gpu, storage, motherboard)
                for src in part.source
            }
        )
        warnings = []
        for part in (os_info, cpu, memory, gpu, storage, motherboard):
            warnings.extend(part.warnings)

        self.last_scan_at = self._now_iso()
        return SystemOverview(
            source=sources,
            collection_status=overall,
            simulated=False,
            collected_at=self.last_scan_at,
            errors=[],
            warnings=list(dict.fromkeys(warnings)),
            os=os_info,
            cpu=cpu,
            memory=memory,
            gpu=gpu,
            storage=storage,
            motherboard=motherboard,
        )

    def probe_utilities_and_paths(self) -> tuple[dict[str, UtilityStatus], dict[str, PathStatus]]:
        """Inspect availability of allowlisted CLI utilities and read-only Linux paths."""
        utility_notes = {
            "dmidecode": "Requires root / CAP_SYS_RAWIO for SMBIOS tables; non-root falls back to /sys/class/dmi/id/.",
            "lscpu": "Reports CPU topology, model, caches, and frequencies.",
            "free": "Reports kernel-visible, used, free, and available memory.",
            "lsblk": "Reports block devices, rotational status (SSD/HDD), and transport (NVMe/SATA/USB).",
            "lspci": "Reports PCIe GPUs and NVMe host controllers.",
            "uname": "Reports kernel release and machine architecture.",
        }
        utilities: dict[str, UtilityStatus] = {}
        for cmd in sorted(ALLOWED_COMMANDS.keys()):
            path = shutil.which(cmd)
            utilities[cmd] = UtilityStatus(
                name=cmd,
                available=path is not None,
                path=path,
                note=utility_notes.get(cmd),
            )

        probe_paths = [
            "/proc/meminfo",
            "/proc/cpuinfo",
            "/proc/version",
            "/etc/os-release",
            "/sys/class/dmi/id/board_name",
            "/sys/block",
        ]
        paths: dict[str, PathStatus] = {}
        for p in probe_paths:
            exists = os.path.exists(p)
            readable = False
            err: str | None = None
            if exists:
                if os.path.isdir(p):
                    _, err = self.file_reader.list_dir(p)
                    readable = err is None
                else:
                    _, err = self.file_reader.read_text(p)
                    readable = err is None
            else:
                err = "Path does not exist on this host."
            paths[p] = PathStatus(path=p, exists=exists, readable=readable, error=err)

        return utilities, paths
