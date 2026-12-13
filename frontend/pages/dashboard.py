"""Dashboard page: CPU, RAM, GPU, Storage, OS, and System Health overview."""

import html

import streamlit as st

from frontend.api_client import BackendClient
from frontend.styles import render_card, status_badge


def render_dashboard(client: BackendClient, demo_mode: bool | None) -> None:
    """Render the main hardware telemetry dashboard."""
    col_h1, col_h2 = st.columns([5, 1])
    with col_h1:
        st.subheader("Hardware Overview")
    with col_h2:
        if st.button("Refresh Scan", use_container_width=True):
            st.rerun()

    try:
        overview = client.get_overview(demo=demo_mode)
    except Exception as exc:
        st.error(f"Could not fetch hardware overview from backend: {exc}")
        return

    if overview.get("simulated"):
        st.markdown(
            '<div class="sage-sim-banner"><strong>SIMULATED DEMO DATA ACTIVE</strong> — '
            "Displaying sample Linux laptop telemetry for preview. Disable Demo Mode in the sidebar to inspect live host hardware.</div>",
            unsafe_allow_html=True,
        )

    os_info = overview.get("os", {})
    cpu = overview.get("cpu", {})
    mem = overview.get("memory", {})
    gpu = overview.get("gpu", {})
    storage = overview.get("storage", {})
    mobo = overview.get("motherboard", {})

    if os_info.get("is_wsl"):
        st.warning(os_info.get("wsl_notes") or "Running inside WSL2; bare-metal visibility may be restricted.")
    elif not os_info.get("is_linux") and not overview.get("simulated"):
        st.info(
            f"Host OS is **{os_info.get('os_name', 'Unknown')}**. Genuine Linux inspection utilities "
            "(`/proc`, `/sys`, `lscpu`, `lsblk`, `lspci`, `dmidecode`) are unavailable natively on non-Linux hosts. "
            "Run on Ubuntu/WSL2 or toggle **Demo Mode (Simulated)** in the sidebar to preview a Linux laptop profile."
        )

    # Top row: CPU & Memory
    c1, c2 = st.columns(2)
    with c1:
        cpu_primary = cpu.get("model_name") or "Unavailable"
        cpu_sub = (
            f"{cpu.get('physical_cores', '?')} physical cores / {cpu.get('logical_cores', '?')} logical CPUs • "
            f"Arch: {cpu.get('architecture', '?')} • Max Clock: {cpu.get('max_clock_mhz') or cpu.get('current_clock_mhz') or '?'} MHz"
            if cpu.get("collection_status") != "unavailable"
            else " ".join(cpu.get("errors") or ["CPU telemetry unavailable"])
        )
        cpu_badges = [status_badge(cpu.get("collection_status", "unavailable"))]
        for s in cpu.get("source", []):
            cpu_badges.append(f'<span class="sage-badge">{html.escape(s)}</span>')
        render_card("Processor (CPU)", cpu_primary, cpu_sub, cpu_badges)

    with c2:
        vis_gib = mem.get("total_visible_ram_gib")
        avail_gib = mem.get("available_ram_gib")
        inst_gib = mem.get("installed_physical_ram_gib")
        if vis_gib is not None:
            ram_primary = f"{vis_gib} GiB Visible"
            if inst_gib is not None:
                ram_primary += f" ({inst_gib} GiB Installed)"
            ram_sub = (
                f"Available now: {avail_gib if avail_gib is not None else '?'} GiB • "
                f"Used: {mem.get('used_ram_gib', '?')} GiB • "
                f"Slots: {mem.get('occupied_slots', '?')}/{mem.get('total_slots', '?')} occupied"
            )
        else:
            ram_primary = "Unavailable"
            ram_sub = " ".join(mem.get("errors") or ["Memory telemetry unavailable"])
        ram_badges = [status_badge(mem.get("collection_status", "unavailable"))]
        ram_badges.append(status_badge(mem.get("upgrade_assessment_status", "insufficient_evidence")))
        for s in mem.get("source", []):
            ram_badges.append(f'<span class="sage-badge">{html.escape(s)}</span>')
        render_card("Memory (RAM)", ram_primary, ram_sub, ram_badges)

    # Middle row: GPU & Storage
    c3, c4 = st.columns(2)
    with c3:
        gpus = gpu.get("gpus", [])
        if gpus:
            gpu_primary = gpus[0].get("model") or "Detected GPU"
            if len(gpus) > 1:
                gpu_primary += f" (+{len(gpus) - 1} more)"
            gpu_sub = " | ".join(
                f"{g.get('pci_slot', '?')}: {g.get('kernel_driver') or 'no driver'}" for g in gpus
            )
        else:
            gpu_primary = "No PCI GPU detected" if gpu.get("collection_status") != "unavailable" else "Unavailable"
            gpu_sub = " ".join(gpu.get("warnings") or gpu.get("errors") or ["Run on bare-metal Linux with lspci."])
        gpu_badges = [status_badge(gpu.get("collection_status", "unavailable"))]
        for s in gpu.get("source", []):
            gpu_badges.append(f'<span class="sage-badge">{html.escape(s)}</span>')
        render_card("Graphics (GPU)", gpu_primary, gpu_sub, gpu_badges)

    with c4:
        disks = storage.get("devices", [])
        if disks:
            d0 = disks[0]
            nvme_label = "NVMe Confirmed" if storage.get("has_nvme_confirmed") else "NVMe Not Confirmed"
            st_primary = f"{len(disks)} Disk(s) — {d0.get('size_gib', '?')} GiB {d0.get('media_type', '')}"
            st_sub = f"Primary: {d0.get('model') or d0.get('path')} • {nvme_label}"
        else:
            st_primary = "Unavailable"
            st_sub = " ".join(storage.get("errors") or storage.get("warnings") or ["No disks detected."])
        st_badges = [status_badge(storage.get("collection_status", "unavailable"))]
        if disks:
            st_badges.append(
                status_badge("confirmed" if storage.get("has_nvme_confirmed") else "insufficient_evidence")
            )
        for s in storage.get("source", []):
            st_badges.append(f'<span class="sage-badge">{html.escape(s)}</span>')
        render_card("Storage", st_primary, st_sub, st_badges)

    # Bottom row: Motherboard & OS/Health
    c5, c6 = st.columns(2)
    with c5:
        board_name = mobo.get("board_name") or mobo.get("product_name")
        board_vendor = mobo.get("board_vendor") or mobo.get("sys_vendor")
        mobo_primary = f"{board_vendor or ''} {board_name}".strip() if board_name else "Unavailable"
        mobo_sub = (
            f"BIOS: {mobo.get('bios_vendor') or '?'} {mobo.get('bios_version') or '?'} ({mobo.get('bios_date') or '?'})"
            if mobo.get("bios_version") or mobo.get("bios_vendor")
            else " ".join(mobo.get("warnings") or mobo.get("errors") or ["DMI motherboard data unavailable."])
        )
        mobo_badges = [status_badge(mobo.get("collection_status", "unavailable"))]
        for s in mobo.get("source", []):
            mobo_badges.append(f'<span class="sage-badge">{html.escape(s)}</span>')
        render_card("Motherboard & BIOS", mobo_primary, mobo_sub, mobo_badges)

    with c6:
        os_primary = os_info.get("distro_pretty_name") or os_info.get("os_name") or "Unknown OS"
        os_sub = (
            f"Kernel: {os_info.get('kernel_release', '?')} • Arch: {os_info.get('architecture', '?')} • "
            f"Host: {os_info.get('hostname', '?')}"
        )
        os_badges = [status_badge(os_info.get("collection_status", "unavailable"))]
        if os_info.get("is_wsl"):
            os_badges.append('<span class="sage-badge sage-badge-warn">WSL2</span>')
        render_card("OS & System Health", os_primary, os_sub, os_badges)

    # Detailed tables when data is available
    if mem.get("modules"):
        with st.expander("Physical Memory Modules (SMBIOS)", expanded=False):
            st.dataframe(mem["modules"], use_container_width=True, hide_index=True)

    if disks:
        with st.expander("Block Storage Devices", expanded=True):
            st.dataframe(disks, use_container_width=True, hide_index=True)

    if gpus:
        with st.expander("Display / GPU Controllers", expanded=False):
            st.dataframe(gpus, use_container_width=True, hide_index=True)
