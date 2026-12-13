"""Custom dark technical UI styling and HTML card helpers for SpecSage AI."""

import html

import streamlit as st


def inject_styles() -> None:
    """Inject refined dark technical CSS styling."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 3.25rem;
            padding-bottom: 2.5rem;
            max-width: 1240px;
        }
        .sage-header {
            border-bottom: 1px solid #1F2937;
            padding-bottom: 0.9rem;
            margin-bottom: 1.25rem;
        }
        .sage-title {
            font-size: 1.75rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: #F8FAFC;
            margin: 0;
        }
        .sage-tagline {
            font-size: 0.92rem;
            color: #94A3B8;
            margin-top: 0.25rem;
        }
        .sage-card {
            background-color: #111827;
            border: 1px solid #1F2937;
            border-radius: 8px;
            padding: 1rem 1.15rem;
            margin-bottom: 0.9rem;
        }
        .sage-card-title {
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #94A3B8;
            font-weight: 600;
            margin-bottom: 0.45rem;
        }
        .sage-metric-main {
            font-size: 1.3rem;
            font-weight: 600;
            color: #F8FAFC;
            line-height: 1.3;
        }
        .sage-metric-sub {
            font-size: 0.86rem;
            color: #9CA3AF;
            margin-top: 0.35rem;
        }
        .sage-badge {
            display: inline-block;
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.74rem;
            padding: 0.16rem 0.5rem;
            border-radius: 4px;
            border: 1px solid #334155;
            background-color: #0F172A;
            color: #CBD5E1;
            margin-right: 0.35rem;
            margin-top: 0.25rem;
        }
        .sage-badge-ok {
            border-color: #065F46;
            background-color: #022C22;
            color: #34D399;
        }
        .sage-badge-warn {
            border-color: #92400E;
            background-color: #451A03;
            color: #FBBF24;
        }
        .sage-badge-info {
            border-color: #075985;
            background-color: #082F49;
            color: #38BDF8;
        }
        .sage-badge-err {
            border-color: #991B1B;
            background-color: #450A0A;
            color: #F87171;
        }
        .sage-sim-banner {
            background-color: #451A03;
            border: 1px solid #B45309;
            color: #FDE68A;
            border-radius: 6px;
            padding: 0.65rem 1rem;
            margin-bottom: 1rem;
            font-size: 0.9rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    """Render an escaped HTML status badge."""
    safe = html.escape(status or "unknown")
    cls = "sage-badge"
    if status in {"ok", "executed", "confirmed", "available"}:
        cls += " sage-badge-ok"
    elif status in {"partial", "cached", "simulated", "insufficient_evidence"}:
        cls += " sage-badge-warn"
    elif status in {"unavailable", "permission_denied", "blocked", "error"}:
        cls += " sage-badge-err"
    else:
        cls += " sage-badge-info"
    return f'<span class="{cls}">{safe}</span>'


def render_card(title: str, primary: str, subtitle: str = "", badges: list[str] | None = None) -> None:
    """Render a clean technical telemetry card."""
    badge_html = "".join(badges or [])
    sub_html = f'<div class="sage-metric-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="sage-card">
            <div class="sage-card-title">{html.escape(title)}</div>
            <div class="sage-metric-main">{html.escape(primary)}</div>
            {sub_html}
            <div style="margin-top:0.55rem;">{badge_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
