"""Main Streamlit application for SpecSage AI."""

import os
import sys
from pathlib import Path

import streamlit as st

# Ensure project root is importable when launched via `streamlit run frontend/app.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.api_client import BackendClient
from frontend.pages.about import render_about
from frontend.pages.assistant import render_assistant
from frontend.pages.dashboard import render_dashboard
from frontend.pages.inspector import render_inspector
from frontend.pages.security import render_security
from frontend.styles import inject_styles

st.set_page_config(
    page_title="SpecSage AI — Linux Hardware Q&A Assistant",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_styles()

client = BackendClient()

# Fetch live backend health for sidebar indicators
health: dict | None = None
backend_error: str | None = None
try:
    health = client.get_health()
except Exception as exc:
    backend_error = str(exc)

with st.sidebar:
    st.markdown("## SpecSage AI")
    st.caption("Your Laptop. Its Hardware. Explained by AI.")
    st.divider()

    page = st.radio(
        "Navigation",
        options=[
            "Dashboard",
            "AI Assistant",
            "System Inspector",
            "Security & Privacy",
            "About",
        ],
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown("**Runtime Status**")
    if health:
        st.success(f"Backend: Online ({health.get('host_os')})")
        if health.get("ollama_available"):
            st.success(f"Ollama: Online ({health.get('ollama_model')})")
        else:
            st.warning("Ollama: Offline (Fallback Ready)")
    else:
        st.error("Backend: Unreachable")
        st.caption(f"Expected at `{client.base_url}`")

    st.divider()
    default_demo = os.environ.get("SPECSAGE_DEMO_MODE", "false").lower() == "true"
    demo_toggle = st.toggle(
        "Demo Mode (Simulated Data)",
        value=default_demo,
        help=(
            "Explicitly preview clearly labeled simulated Linux laptop hardware. "
            "Leave OFF to inspect genuine host telemetry."
        ),
    )
    demo_param: bool | None = True if demo_toggle else False

st.markdown(
    """
    <div class="sage-header">
        <div class="sage-title">SpecSage AI</div>
        <div class="sage-tagline">Your Laptop. Its Hardware. Explained by AI.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if backend_error and page in {"Dashboard", "AI Assistant", "System Inspector"}:
    st.error(
        f"Cannot connect to SpecSage AI FastAPI backend at `{client.base_url}`.\n\n"
        "Start the backend with: `uvicorn backend.main:app --host 127.0.0.1 --port 8000`"
    )

if page == "Dashboard":
    render_dashboard(client, demo_param)
elif page == "AI Assistant":
    render_assistant(client, demo_param, health)
elif page == "System Inspector":
    render_inspector(client, demo_param)
elif page == "Security & Privacy":
    render_security()
elif page == "About":
    render_about()
