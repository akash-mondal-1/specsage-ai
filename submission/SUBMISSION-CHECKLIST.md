# SpecSage AI — Final Submission Checklist

Deadline: **December 14, 2026, 10:00 AM**

| # | Submission Item | Status | Notes / Location |
|---|---|---|---|
| 1 | Core application architecture (Streamlit + FastAPI + AI + Security + Hardware) | Completed | `backend/` and `frontend/` |
| 2 | 7 Linux hardware inspection tools & deterministic parsers | Completed | `backend/hardware/inspector.py`, `parsers.py` |
| 3 | Security layer (`shell=False`, allowlist, no `sudo`, prompt injection defense) | Completed | `backend/security/` |
| 4 | Ollama tool calling + Deterministic fallback planner + multi-turn cache | Completed | `backend/ai/` |
| 5 | All 9+ FastAPI REST endpoints with Pydantic v2 validation | Completed | `backend/api/routes.py` |
| 6 | Automated Pytest suite & Ruff lint passing | Completed | `tests/` (32 tests, 0 lint errors) |
| 7 | Streamlit Community Cloud safe demo entrypoint (`streamlit_app.py`) | Completed | `streamlit_app.py`, `frontend/cloud_demo_client.py`, `.streamlit/config.toml` |
| 8 | Automated screenshots (`01-dashboard.png` .. `06-about-architecture.png`) | Completed | `submission/evidence/screenshots/` (6 verified PNGs, kept locally / gitignored) |
| 9 | Automated demo video (`specsage-demo.webm`) | Completed | `submission/evidence/specsage-demo.webm` (kept locally / gitignored) |
| 10 | Submission documentation (`README-SUBMISSION.md`, `DEMO-SCRIPT.md`) | Completed | `submission/` |
| 11 | Public GitHub repository (`akash-mondal-1/specsage-ai`, `main`) | Completed | https://github.com/akash-mondal-1/specsage-ai |
| 12 | Live Ubuntu/Linux + Ollama `qwen2.5:3b-instruct` verification | Requires manual action | Current machine is Windows without active WSL2/Ollama; run on Ubuntu laptop if bare-metal demo is desired |
| 13 | Streamlit Community Cloud public deployment click-through | Requires manual action | Connect `akash-mondal-1/specsage-ai` (`main`, `streamlit_app.py`) on share.streamlit.io |
| 14 | Final submission portal upload (GitHub URL + screenshots/video) | Requires manual action | Upload local evidence from `submission/evidence/` |
