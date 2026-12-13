"""System Inspector page: utility availability, permissions, and raw JSON output."""

import streamlit as st

from frontend.api_client import BackendClient


def render_inspector(client: BackendClient, demo_mode: bool | None) -> None:
    """Render system utility availability, permission diagnostics, and raw inspection JSON."""
    st.subheader("System Inspector & Diagnostics")

    try:
        caps = client.get_capabilities()
    except Exception as exc:
        st.error(f"Could not fetch capabilities report: {exc}")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Host OS", caps.get("host_os", "unknown"))
    c2.metric("Linux Environment", "Yes" if caps.get("is_linux") else "No")
    c3.metric("Ollama Status", "Online" if caps.get("ollama", {}).get("available") else "Offline")

    if caps.get("last_scan_at"):
        st.caption(f"Last inspection timestamp: `{caps['last_scan_at']}`")

    if caps.get("wsl_notes"):
        st.warning(caps["wsl_notes"])

    st.markdown("#### Allowlisted Linux Utilities (`shutil.which`)")
    util_rows = [
        {
            "Utility": name,
            "Available": "Yes" if info.get("available") else "No",
            "Resolved Path": info.get("path") or "—",
            "Notes": info.get("note") or "",
        }
        for name, info in caps.get("utilities", {}).items()
    ]
    st.dataframe(util_rows, use_container_width=True, hide_index=True)

    st.markdown("#### Read-Only System Paths (`/proc`, `/sys`, `/etc`)")
    path_rows = [
        {
            "Path": p,
            "Exists": "Yes" if info.get("exists") else "No",
            "Readable": "Yes" if info.get("readable") else "No",
            "Diagnostic": info.get("error") or "OK",
        }
        for p, info in caps.get("paths", {}).items()
    ]
    st.dataframe(path_rows, use_container_width=True, hide_index=True)

    st.markdown("#### Local Ollama Runtime")
    ollama = caps.get("ollama", {})
    st.json(ollama)

    st.markdown("#### Raw Structured Inspection Output")
    endpoint = st.selectbox(
        "Inspect Endpoint",
        options=["overview", "cpu", "memory", "gpu", "storage", "motherboard", "os"],
    )
    if st.button("Run Endpoint Inspection"):
        try:
            payload = client.get_hardware_section(endpoint, demo=demo_mode)
            st.json(payload)
        except Exception as exc:
            st.error(f"Inspection failed: {exc}")
