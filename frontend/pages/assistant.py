"""AI Assistant page: natural-language hardware Q&A with tool provenance."""

import html
import uuid

import streamlit as st

from frontend.api_client import BackendClient
from frontend.styles import status_badge

EXAMPLE_QUESTIONS = [
    "How much RAM do I have?",
    "What processor is installed?",
    "Is my SSD NVMe?",
    "What GPU do I have?",
    "How many RAM slots are occupied?",
    "Can I upgrade my RAM?",
    "What is my motherboard model?",
]


def _init_chat_state() -> None:
    if "chat_session_id" not in st.session_state:
        st.session_state.chat_session_id = str(uuid.uuid4())
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []


def render_assistant(client: BackendClient, demo_mode: bool | None, health: dict | None) -> None:
    """Render the interactive SpecSage AI chat experience."""
    _init_chat_state()

    st.subheader("AI Hardware Assistant")

    if demo_mode:
        st.markdown(
            '<div class="sage-sim-banner"><strong>DEMO MODE</strong> — '
            "The assistant is inspecting clearly labeled simulated Linux laptop hardware.</div>",
            unsafe_allow_html=True,
        )

    # Controls row
    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([2, 2, 1.4, 1.2])
    with ctrl1:
        mode = st.selectbox(
            "Planner Mode",
            options=["auto", "ollama", "fallback"],
            index=0,
            help="'auto' uses local Ollama when available and falls back safely to the deterministic tool planner.",
        )
    with ctrl2:
        default_model = (health or {}).get("ollama_model") or "qwen2.5:3b-instruct"
        model_override = st.text_input("Ollama Model", value=default_model)
    with ctrl3:
        force_refresh = st.checkbox("Force fresh scan", value=False)
    with ctrl4:
        st.write("")
        if st.button("Clear Chat", use_container_width=True):
            try:
                client.clear_session(st.session_state.chat_session_id)
            except Exception:
                pass
            st.session_state.chat_session_id = str(uuid.uuid4())
            st.session_state.chat_messages = []
            st.rerun()

    # Quick-ask prompt chips
    st.caption("Quick hardware questions:")
    chip_cols = st.columns(4)
    queued_prompt: str | None = None
    for idx, q in enumerate(EXAMPLE_QUESTIONS):
        with chip_cols[idx % 4]:
            if st.button(q, key=f"chip_{idx}", use_container_width=True):
                queued_prompt = q

    # Render history
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            meta = msg.get("meta")
            if meta:
                _render_message_provenance(meta)

    user_input = st.chat_input("Ask a question about your laptop's CPU, RAM, GPU, NVMe SSD, or motherboard...")
    prompt = queued_prompt or user_input

    if prompt:
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Running read-only inspection tools and generating grounded answer..."):
                try:
                    res = client.send_chat(
                        message=prompt,
                        session_id=st.session_state.chat_session_id,
                        model=model_override.strip() or None,
                        mode=mode,
                        force_refresh=force_refresh,
                        demo_mode=demo_mode,
                    )
                    st.markdown(res["answer"])
                    _render_message_provenance(res)
                    st.session_state.chat_messages.append(
                        {"role": "assistant", "content": res["answer"], "meta": res}
                    )
                except Exception as exc:
                    err_msg = f"Failed to get response from SpecSage AI backend: {exc}"
                    st.error(err_msg)
                    st.session_state.chat_messages.append({"role": "assistant", "content": err_msg})


def _render_message_provenance(res: dict) -> None:
    """Display tool execution badges, engine mode, and warnings."""
    engine = res.get("engine", "unknown")
    model = res.get("model_used") or "unknown"
    tools = res.get("tools_used", [])
    sources = res.get("evidence_sources", [])

    badges = [
        f'<span class="sage-badge sage-badge-info">Engine: {html.escape(engine)}</span>',
        f'<span class="sage-badge">Model: {html.escape(model)}</span>',
    ]
    for t in tools:
        badges.append(
            f'<span class="sage-badge">{html.escape(t.get("tool_name", ""))}: '
            f'{html.escape(t.get("status", ""))} ({t.get("duration_ms", 0)}ms)</span>'
        )
    st.markdown(" ".join(badges), unsafe_allow_html=True)

    if res.get("prompt_injection_detected"):
        st.warning("Input contained prompt-injection or shell syntax; neutralized and never executed.")

    if res.get("warnings"):
        with st.expander("Notices & Limitations", expanded=False):
            for w in res["warnings"]:
                st.write(f"- {w}")

    if tools or sources:
        with st.expander("Tool Execution Trace & Evidence Sources", expanded=False):
            if sources:
                st.caption("Sources: " + ", ".join(f"`{s}`" for s in sources))
            for t in tools:
                st.markdown(
                    f"{status_badge(t.get('status', 'unknown'))} **`{t.get('tool_name')}`** — {t.get('summary', '')}",
                    unsafe_allow_html=True,
                )
