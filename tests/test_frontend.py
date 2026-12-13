"""Automated Streamlit UI rendering tests using streamlit.testing.v1.AppTest."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from backend.hardware.demo_data import get_simulated_system_overview


class MockBackendClient:
    """In-process mock for BackendClient so Streamlit tests run without external servers."""

    def __init__(self, *args, **kwargs):
        self.base_url = "http://127.0.0.1:8000"

    def get_health(self):
        return {
            "status": "ok",
            "app_name": "SpecSage AI",
            "version": "1.0.0",
            "host_os": "Linux",
            "is_linux": True,
            "is_wsl": False,
            "demo_mode": False,
            "ollama_available": False,
            "ollama_model": "qwen2.5:3b-instruct",
        }

    def get_overview(self, demo=None):
        return get_simulated_system_overview().model_dump()

    def get_hardware_section(self, section, demo=None):
        ov = get_simulated_system_overview().model_dump()
        return ov if section == "overview" else ov[section]

    def get_capabilities(self):
        return {
            "host_os": "Linux",
            "is_linux": True,
            "is_wsl": False,
            "wsl_notes": None,
            "demo_mode": False,
            "last_scan_at": "2026-12-13T00:00:00Z",
            "utilities": {
                "lscpu": {"name": "lscpu", "available": True, "path": "/usr/bin/lscpu", "note": "CPU"}
            },
            "paths": {
                "/proc/meminfo": {"path": "/proc/meminfo", "exists": True, "readable": True, "error": None}
            },
            "ollama": {
                "available": False,
                "base_url": "http://127.0.0.1:11434",
                "configured_model": "qwen2.5:3b-instruct",
                "installed_models": [],
                "error": "Connection refused",
            },
        }

    def send_chat(self, **kwargs):
        return {
            "session_id": kwargs.get("session_id") or "test-session",
            "answer": "**Memory (RAM)**: 16.0 GiB installed, 9.8 GiB available.",
            "engine": "deterministic_fallback",
            "model_used": "deterministic-planner-v1",
            "tools_used": [
                {
                    "tool_name": "get_memory_info",
                    "arguments": {"refresh": False},
                    "status": "executed",
                    "source": ["simulated:/proc/meminfo"],
                    "collection_status": "simulated",
                    "duration_ms": 1.2,
                    "summary": "Executed get_memory_info.",
                }
            ],
            "evidence_sources": ["simulated:/proc/meminfo"],
            "warnings": [],
            "prompt_injection_detected": False,
            "simulated": True,
        }

    def clear_session(self, session_id):
        return None


def test_streamlit_all_pages_render_without_exceptions(monkeypatch):
    monkeypatch.setattr("frontend.api_client.BackendClient", MockBackendClient)

    app_path = Path(__file__).resolve().parent.parent / "frontend" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=10)
    at.run()
    assert not at.exception

    # Navigate across every page in the sidebar radio
    for page_name in [
        "Dashboard",
        "AI Assistant",
        "System Inspector",
        "Security & Privacy",
        "About",
    ]:
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception, f"Exception on page {page_name}: {at.exception}"

    # Switch back to AI Assistant and trigger a quick-ask button
    at.sidebar.radio[0].set_value("AI Assistant").run()
    ram_btn = next(b for b in at.button if "How much RAM" in b.label)
    ram_btn.click().run()
    assert not at.exception
    assert any("16.0 GiB" in m.value for m in at.markdown)


def test_cloud_demo_entrypoint_renders_and_answers():
    cloud_app = Path(__file__).resolve().parent.parent / "streamlit_app.py"
    at = AppTest.from_file(str(cloud_app), default_timeout=10)
    at.run()
    assert not at.exception

    for page_name in [
        "Dashboard",
        "AI Assistant",
        "System Inspector",
        "Security & Privacy",
        "About",
    ]:
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception, f"Cloud demo exception on {page_name}: {at.exception}"

    at.sidebar.radio[0].set_value("AI Assistant").run()
    ram_btn = next(b for b in at.button if "How much RAM" in b.label)
    ram_btn.click().run()
    assert not at.exception
    assert any("16.0 GiB" in m.value for m in at.markdown)
