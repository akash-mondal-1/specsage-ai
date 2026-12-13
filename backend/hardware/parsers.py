"""Pure, deterministic parsers for Linux hardware utilities, procfs, and sysfs."""

import json
import re
from typing import Any

from backend.schemas.hardware import GpuDevice, MemoryModule, StorageDevice
from backend.security.sanitizer import sanitize_untrusted_text

BYTES_PER_GIB = 1024**3


def bytes_to_gib(value: int | None) -> float | None:
    """Convert raw bytes to GiB rounded to 2 decimal places."""
    if value is None:
        return None
    return round(value / BYTES_PER_GIB, 2)


def _safe_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    s = str(val).strip()
    m = re.search(r"-?\d+", s)
    return int(m.group(0)) if m else None


def _safe_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", "")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None


def parse_size_to_bytes(size_str: str | None) -> int | None:
    """Parse human-readable memory/disk sizes like '16 GB', '16384 MB', '512 GiB', '64 GB'."""
    if not size_str:
        return None
    text = size_str.strip()
    if text.lower() in {"no module installed", "not installed", "unknown", "none", "n/a"}:
        return None
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(B|KB|KiB|MB|MiB|GB|GiB|TB|TiB)?$", text, re.IGNORECASE)
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or "B").lower()
    multipliers = {
        "b": 1,
        "kb": 1024,  # dmidecode reports KB/MB/GB in binary powers
        "kib": 1024,
        "mb": 1024**2,
        "mib": 1024**2,
        "gb": 1024**3,
        "gib": 1024**3,
        "tb": 1024**4,
        "tib": 1024**4,
    }
    return int(num * multipliers.get(unit, 1))


# ---------------------------------------------------------------------------
# CPU Parsers
# ---------------------------------------------------------------------------


def parse_lscpu_json(raw: str) -> dict[str, Any]:
    """Parse `lscpu -J` / `lscpu --json` output into normalized fields."""
    data = json.loads(raw)
    entries = data.get("lscpu", [])
    kv: dict[str, str] = {}
    for item in entries:
        field = str(item.get("field", "")).rstrip(":").strip().lower()
        val = str(item.get("data", "")).strip()
        if field:
            kv[field] = val
    return _map_lscpu_kv(kv)


def parse_lscpu_text(raw: str) -> dict[str, Any]:
    """Parse standard `lscpu` key:value text output."""
    kv: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        kv[k.strip().lower()] = v.strip()
    return _map_lscpu_kv(kv)


def _map_lscpu_kv(kv: dict[str, str]) -> dict[str, Any]:
    logical = _safe_int(kv.get("cpu(s)"))
    threads_per_core = _safe_int(kv.get("thread(s) per core"))
    cores_per_socket = _safe_int(kv.get("core(s) per socket"))
    sockets = _safe_int(kv.get("socket(s)"))
    physical = None
    if cores_per_socket is not None and sockets is not None:
        physical = cores_per_socket * sockets
    elif logical is not None and threads_per_core and threads_per_core > 0:
        physical = logical // threads_per_core

    flags_raw = kv.get("flags", "")
    interesting_flags = [
        f for f in flags_raw.split() if f in {"avx", "avx2", "avx512f", "vmx", "svm", "aes", "sse4_2"}
    ]

    return {
        "model_name": sanitize_untrusted_text(kv.get("model name", "")) or None,
        "vendor": sanitize_untrusted_text(kv.get("vendor id", "")) or None,
        "architecture": sanitize_untrusted_text(kv.get("architecture", "")) or None,
        "logical_cores": logical,
        "physical_cores": physical,
        "sockets": sockets,
        "threads_per_core": threads_per_core,
        "max_clock_mhz": _safe_float(kv.get("cpu max mhz")),
        "min_clock_mhz": _safe_float(kv.get("cpu min mhz")),
        "current_clock_mhz": _safe_float(kv.get("cpu mhz")),
        "l1d_cache": sanitize_untrusted_text(kv.get("l1d cache", "")) or None,
        "l1i_cache": sanitize_untrusted_text(kv.get("l1i cache", "")) or None,
        "l2_cache": sanitize_untrusted_text(kv.get("l2 cache", "")) or None,
        "l3_cache": sanitize_untrusted_text(kv.get("l3 cache", "")) or None,
        "virtualization": sanitize_untrusted_text(kv.get("virtualization", "")) or None,
        "flags_sample": interesting_flags[:12],
    }


def parse_proc_cpuinfo(raw: str) -> dict[str, Any]:
    """Parse `/proc/cpuinfo` as fallback or supplement to `lscpu`."""
    processors: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip():
            if current:
                processors.append(current)
                current = {}
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            current[k.strip().lower()] = v.strip()
    if current:
        processors.append(current)

    if not processors:
        return {}

    first = processors[0]
    mhz_values = [_safe_float(p.get("cpu mhz")) for p in processors if p.get("cpu mhz")]
    mhz_clean = [m for m in mhz_values if m is not None]
    avg_mhz = round(sum(mhz_clean) / len(mhz_clean), 2) if mhz_clean else None

    core_ids = {
        (p.get("physical id", "0"), p.get("core id"))
        for p in processors
        if p.get("core id") is not None
    }
    physical_cores = len(core_ids) if core_ids else _safe_int(first.get("cpu cores"))
    flags_raw = first.get("flags", "")
    interesting_flags = [
        f for f in flags_raw.split() if f in {"avx", "avx2", "avx512f", "vmx", "svm", "aes", "sse4_2"}
    ]

    return {
        "model_name": sanitize_untrusted_text(first.get("model name", "")) or None,
        "vendor": sanitize_untrusted_text(first.get("vendor_id", "")) or None,
        "logical_cores": len(processors),
        "physical_cores": physical_cores,
        "current_clock_mhz": avg_mhz,
        "flags_sample": interesting_flags[:12],
    }


# ---------------------------------------------------------------------------
# Memory Parsers
# ---------------------------------------------------------------------------


def parse_proc_meminfo(raw: str) -> dict[str, int | None]:
    """Parse `/proc/meminfo` (values are in KiB) into bytes."""
    kb_map: dict[str, int] = {}
    for line in raw.splitlines():
        m = re.match(r"^([A-Za-z0-9_()]+):\s+(\d+)\s*kB?", line.strip())
        if m:
            kb_map[m.group(1)] = int(m.group(2))

    def to_bytes(key: str) -> int | None:
        return kb_map[key] * 1024 if key in kb_map else None

    total = to_bytes("MemTotal")
    free = to_bytes("MemFree")
    available = to_bytes("MemAvailable")
    buffers = to_bytes("Buffers") or 0
    cached = to_bytes("Cached") or 0
    reclaimable = to_bytes("SReclaimable") or 0

    used = None
    if total is not None:
        if available is not None:
            used = max(0, total - available)
        elif free is not None:
            used = max(0, total - free - buffers - cached - reclaimable)

    return {
        "total_visible_ram_bytes": total,
        "available_ram_bytes": available,
        "free_ram_bytes": free,
        "used_ram_bytes": used,
        "swap_total_bytes": to_bytes("SwapTotal"),
        "swap_free_bytes": to_bytes("SwapFree"),
    }


def parse_free_bytes(raw: str) -> dict[str, int | None]:
    """Parse `free -b` output into bytes."""
    result: dict[str, int | None] = {}
    for line in raw.splitlines():
        parts = line.split()
        if not parts:
            continue
        label = parts[0].rstrip(":").lower()
        if label == "mem" and len(parts) >= 4:
            result["total_visible_ram_bytes"] = _safe_int(parts[1])
            result["used_ram_bytes"] = _safe_int(parts[2])
            result["free_ram_bytes"] = _safe_int(parts[3])
            if len(parts) >= 7:
                result["available_ram_bytes"] = _safe_int(parts[6])
        elif label == "swap" and len(parts) >= 4:
            result["swap_total_bytes"] = _safe_int(parts[1])
            result["swap_free_bytes"] = _safe_int(parts[3])
    return result


def parse_dmidecode_memory(raw: str) -> dict[str, Any]:
    """Parse `dmidecode -t memory` sections for physical DIMMs, slots, and max capacity."""
    handles = re.split(r"(?=^Handle\s+0x[0-9a-fA-F]+)", raw, flags=re.MULTILINE)
    max_capacity_bytes: int | None = None
    array_devices_count: int | None = None
    modules: list[MemoryModule] = []

    for block in handles:
        lines = [ln.rstrip() for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        section_title = lines[1].strip().lower()
        kv: dict[str, str] = {}
        for ln in lines[2:]:
            if ":" in ln:
                k, v = ln.split(":", 1)
                kv[k.strip().lower()] = v.strip()

        if "physical memory array" in section_title:
            cap = parse_size_to_bytes(kv.get("maximum capacity"))
            if cap is not None:
                max_capacity_bytes = (max_capacity_bytes or 0) + cap
            num_dev = _safe_int(kv.get("number of devices"))
            if num_dev is not None:
                array_devices_count = (array_devices_count or 0) + num_dev

        elif section_title == "memory device":
            size_str = kv.get("size", "")
            size_bytes = parse_size_to_bytes(size_str)
            populated = size_bytes is not None and size_bytes > 0
            speed_val = _safe_int(kv.get("configured memory speed") or kv.get("speed"))
            modules.append(
                MemoryModule(
                    locator=sanitize_untrusted_text(kv.get("locator", "")) or None,
                    bank_locator=sanitize_untrusted_text(kv.get("bank locator", "")) or None,
                    populated=populated,
                    size_bytes=size_bytes,
                    size_gib=bytes_to_gib(size_bytes),
                    mem_type=sanitize_untrusted_text(kv.get("type", "")) or None,
                    speed_mts=speed_val,
                    manufacturer=sanitize_untrusted_text(kv.get("manufacturer", "")) or None,
                    form_factor=sanitize_untrusted_text(kv.get("form factor", "")) or None,
                )
            )

    total_slots = len(modules) if modules else array_devices_count
    occupied_slots = sum(1 for m in modules if m.populated) if modules else None
    free_slots = (
        max(0, total_slots - occupied_slots)
        if total_slots is not None and occupied_slots is not None
        else None
    )
    installed_physical_bytes = (
        sum(m.size_bytes for m in modules if m.populated and m.size_bytes)
        if modules and any(m.populated for m in modules)
        else None
    )

    return {
        "modules": modules,
        "total_slots": total_slots,
        "occupied_slots": occupied_slots,
        "free_slots": free_slots,
        "max_supported_ram_bytes": max_capacity_bytes,
        "installed_physical_ram_bytes": installed_physical_bytes,
    }


# ---------------------------------------------------------------------------
# GPU & PCI Parsers
# ---------------------------------------------------------------------------

GPU_CLASS_PREFIXES = ("vga compatible controller", "3d controller", "display controller")


def parse_lspci_vmm_gpus(raw: str) -> list[GpuDevice]:
    """Parse `lspci -vmm -nn` output for VGA/3D/Display controllers."""
    blocks = re.split(r"\n\s*\n", raw.strip())
    gpus: list[GpuDevice] = []
    for block in blocks:
        kv: dict[str, str] = {}
        for line in block.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                kv[k.strip().lower()] = v.strip()
        dev_class = kv.get("class", "")
        if not any(dev_class.lower().startswith(p) for p in GPU_CLASS_PREFIXES):
            continue
        gpus.append(
            GpuDevice(
                pci_slot=sanitize_untrusted_text(kv.get("slot", "")) or None,
                device_class=sanitize_untrusted_text(dev_class) or None,
                vendor=sanitize_untrusted_text(kv.get("vendor", "")) or None,
                model=sanitize_untrusted_text(kv.get("device", "")) or None,
                subsystem=sanitize_untrusted_text(kv.get("sdevice", "")) or None,
                kernel_driver=sanitize_untrusted_text(kv.get("driver", "")) or None,
            )
        )
    return gpus


def parse_lspci_nnk(raw: str) -> tuple[list[GpuDevice], list[str]]:
    """Parse `lspci -nnk` output for GPU devices (with kernel driver) and NVMe controllers."""
    gpus: list[GpuDevice] = []
    nvme_controllers: list[str] = []

    current_header: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        if not current_header:
            return
        m = re.match(r"^([0-9a-fA-F:.]+)\s+([^:]+):\s+(.+)$", current_header)
        if not m:
            return
        slot, dev_class, desc = m.group(1), m.group(2).strip(), m.group(3).strip()
        driver = None
        subsystem = None
        for ln in current_lines:
            s = ln.strip()
            if s.lower().startswith("kernel driver in use:"):
                driver = s.split(":", 1)[1].strip()
            elif s.lower().startswith("subsystem:"):
                subsystem = s.split(":", 1)[1].strip()

        low_class = dev_class.lower()
        if "non-volatile memory" in low_class or "nvme" in desc.lower():
            nvme_controllers.append(sanitize_untrusted_text(f"{slot} {desc}"))

        if any(p in low_class for p in ("vga compatible controller", "3d controller", "display controller")):
            vendor = desc.split()[0] if desc else None
            gpus.append(
                GpuDevice(
                    pci_slot=sanitize_untrusted_text(slot),
                    device_class=sanitize_untrusted_text(dev_class),
                    vendor=sanitize_untrusted_text(vendor) if vendor else None,
                    model=sanitize_untrusted_text(desc),
                    subsystem=sanitize_untrusted_text(subsystem) if subsystem else None,
                    kernel_driver=sanitize_untrusted_text(driver) if driver else None,
                )
            )

    for line in raw.splitlines():
        if not line.strip():
            continue
        if not line.startswith((" ", "\t")):
            flush()
            current_header = line.strip()
            current_lines = []
        else:
            current_lines.append(line)
    flush()
    return gpus, nvme_controllers


# ---------------------------------------------------------------------------
# Storage Parsers
# ---------------------------------------------------------------------------


def parse_lsblk_json(raw: str) -> list[StorageDevice]:
    """Parse `lsblk -J -b ...` JSON output into structured StorageDevice records."""
    data = json.loads(raw)
    devices: list[StorageDevice] = []
    for dev in data.get("blockdevices", []):
        dev_type = str(dev.get("type", "")).lower()
        if dev_type not in {"disk", ""}:
            continue
        name = sanitize_untrusted_text(str(dev.get("name", "")))
        if not name:
            continue

        rota_raw = dev.get("rota")
        rotational: bool | None = None
        if isinstance(rota_raw, bool):
            rotational = rota_raw
        elif rota_raw is not None:
            s = str(rota_raw).strip().lower()
            if s in {"1", "true"}:
                rotational = True
            elif s in {"0", "false"}:
                rotational = False

        rm_raw = dev.get("rm")
        removable = bool(rm_raw) if isinstance(rm_raw, bool) else str(rm_raw).strip() in {"1", "true"}

        tran_raw = str(dev.get("tran") or "").strip().lower()
        transport = sanitize_untrusted_text(tran_raw) or None

        nvme_confirmed = False
        nvme_evidence: str | None = None
        if tran_raw == "nvme":
            nvme_confirmed = True
            nvme_evidence = "lsblk TRAN=nvme"
        elif name.startswith("nvme"):
            nvme_confirmed = True
            nvme_evidence = f"NVMe namespace device node /dev/{name}"

        if name.startswith(("loop", "zram", "ram")):
            media_type = "Virtual"
        elif removable and tran_raw == "usb":
            media_type = "Removable"
        elif rotational is False or nvme_confirmed:
            media_type = "SSD"
        elif rotational is True:
            media_type = "HDD"
        else:
            media_type = "unknown"

        mountpoints: list[str] = []
        for mp in dev.get("mountpoints") or []:
            if mp:
                mountpoints.append(sanitize_untrusted_text(str(mp)))
        if dev.get("mountpoint"):
            mountpoints.append(sanitize_untrusted_text(str(dev["mountpoint"])))
        for child in dev.get("children") or []:
            for mp in child.get("mountpoints") or []:
                if mp:
                    mountpoints.append(sanitize_untrusted_text(str(mp)))
            if child.get("mountpoint"):
                mountpoints.append(sanitize_untrusted_text(str(child["mountpoint"])))

        size_bytes = _safe_int(dev.get("size"))
        model = sanitize_untrusted_text(str(dev.get("model") or "")) or None

        devices.append(
            StorageDevice(
                name=name,
                path=f"/dev/{name}",
                model=model,
                size_bytes=size_bytes,
                size_gib=bytes_to_gib(size_bytes),
                device_type=dev_type or "disk",
                media_type=media_type,
                transport=transport,
                nvme_confirmed=nvme_confirmed,
                nvme_evidence=nvme_evidence,
                rotational=rotational,
                removable=removable,
                mountpoints=sorted(set(mountpoints)),
            )
        )
    return devices


# ---------------------------------------------------------------------------
# Motherboard / DMI & OS Parsers
# ---------------------------------------------------------------------------


def parse_dmidecode_kv(raw: str) -> dict[str, str]:
    """Parse key-value pairs from single-section `dmidecode -t <type>` output."""
    kv: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        clean_k = k.strip().lower()
        clean_v = sanitize_untrusted_text(v.strip())
        if clean_k and clean_v and clean_v.lower() not in {"not specified", "to be filled by o.e.m."}:
            kv[clean_k] = clean_v
    return kv


def parse_os_release(raw: str) -> dict[str, str]:
    """Parse `/etc/os-release` key=value pairs."""
    result: dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        result[k.strip()] = sanitize_untrusted_text(v.strip().strip('"').strip("'"))
    return result


def detect_wsl(proc_version: str | None, kernel_release: str | None) -> tuple[bool, str | None]:
    """Detect whether the Linux environment is running inside WSL/WSL2."""
    combined = f"{proc_version or ''} {kernel_release or ''}".lower()
    if "microsoft" in combined or "wsl" in combined:
        return True, (
            "Running inside Windows Subsystem for Linux (WSL2). Kernel-virtualized devices "
            "(vGPU/virtual disks/SMBIOS) may hide physical laptop motherboard, DIMM slots, "
            "or bare-metal NVMe controller details."
        )
    return False, None
