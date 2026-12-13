"""Streamlit Community Cloud Demo entrypoint for SpecSage AI.

IMPORTANT:
- This entrypoint runs an explicitly labeled, read-only SIMULATED DEMO using sample Linux laptop data.
- It NEVER inspects the visitor's physical laptop or exposes cloud container hardware/secrets.
- For genuine local hardware inspection on Linux/Ubuntu, run `backend.main:app` + `frontend/app.py`.
"""

import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.cloud_demo_client import CloudDemoClient
from frontend.pages.about import render_about
from frontend.pages.assistant import render_assistant
from frontend.pages.dashboard import render_dashboard
from frontend.pages.inspector import render_inspector
from frontend.pages.security import render_security
from frontend.styles import inject_styles

st.set_page_config(
    page_title="SpecSage AI — Public Cloud Demo (Simulated)",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_styles()

if "cloud_demo_client" not in st.session_state:
    st.session_state.cloud_demo_client = CloudDemoClient()

client: CloudDemoClient = st.session_state.cloud_demo_client
health = client.get_health()

with st.sidebar:
    st.markdown("## SpecSage AI")
    st.caption("Your Laptop. Its Hardware. Explained by AI.")
    st.warning("PUBLIC CLOUD DEMO\n\nSimulated dataset only — does not inspect your physical laptop.")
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
    st.info("Mode: Simulated Cloud Demo")
    st.warning("Planner: Deterministic Tool Planner")
    st.caption("Run locally on Ubuntu/Linux with Ollama for live inspection.")

st.markdown(
    """
    <div class="sage-header">
        <div class="sage-title">SpecSage AI <span class="sage-badge sage-badge-warn">PUBLIC CLOUD DEMO</span></div>
        <div class="sage-tagline">Your Laptop. Its Hardware. Explained by AI. — Interactive Simulated Preview</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.info(
    "**Interactive Cloud Demo:** This hosted preview uses clearly labeled simulated Linux laptop telemetry "
    "and does **not** inspect your visitor laptop or server host. To inspect real Linux hardware locally with Ollama, "
    "run `uvicorn backend.main:app` and `streamlit run frontend/app.py`."
)

if page == "Dashboard":
    render_dashboard(client, demo_mode=True)
elif page == "AI Assistant":
    render_assistant(client, demo_mode=True, health=health)
elif page == "System Inspector":
    render_inspector(client, demo_mode=True)
elif page == "Security & Privacy":
    render_security()
elif page == "About":
    render_about()
