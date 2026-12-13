# SpecSage AI — Final Submission Overview

**Tagline:** *Your Laptop. Its Hardware. Explained by AI.*
**GitHub Repository:** https://github.com/akash-mondal-1/specsage-ai (`main` branch)
**Public Cloud Demo URL:** *Not yet deployed — requires one-click Streamlit Community Cloud deployment pointing to `streamlit_app.py` (see Section 10).*

---

## 1. Project Summary

SpecSage AI is a local-first, read-only AI-powered Linux Hardware Q&A Assistant. Users can inspect CPU, RAM, GPU, storage, motherboard, and OS telemetry via an interactive dark technical dashboard and ask natural-language hardware questions backed strictly by real system inspection evidence—never hallucinated specifications.

## 2. Problem Statement

General AI chatbots cannot safely inspect a user's actual Linux laptop and frequently fabricate plausible specifications. Conversely, naive agents that grant an LLM raw shell access create severe command-injection and privilege-escalation risks. Meanwhile, raw Linux tools (`lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, `/proc/*`, `/sys/*`) require technical knowledge to interpret correctly—such as distinguishing installed physical DIMM capacity from kernel-visible and currently available RAM, or SATA SSDs from confirmed NVMe devices.

## 3. Solution & Key Features

- **7 Independent Read-Only Inspection Tools**: `get_cpu_info`, `get_memory_info`, `get_gpu_info`, `get_storage_info`, `get_motherboard_info`, `get_os_info`, and `get_system_overview`.
- **Zero-Hallucination Grounding**: Missing tools, permission errors (`dmidecode` without `root`), and virtualization boundaries (WSL2) are explicitly reported instead of guessing values.
- **Technical Precision**:
  - Distinguishes **installed physical RAM** (SMBIOS), **kernel-visible total RAM** (`MemTotal`), and **currently available RAM** (`MemAvailable`).
  - Distinguishes **detected media type** (`SSD`/`HDD`) from **confirmed NVMe** (`nvme_confirmed` + evidence).
  - Confirms **RAM upgradeability** (free slots & max supported capacity) only when SMBIOS evidence is verified.
- **Local AI + Deterministic Fallback**: Uses local **Ollama** (`qwen2.5:3b-instruct`) tool calling when available and automatically falls back to a rule-based `DeterministicPlanner` executing the exact same validated tools when Ollama is offline.
- **Safe Cloud Demo Mode (`streamlit_app.py`)**: Provides an explicitly labeled simulated preview entrypoint suitable for Streamlit Community Cloud without exposing host hardware or weakening security.

## 4. Technology Stack

- **Frontend:** Streamlit (`frontend/app.py` for local mode, `streamlit_app.py` for safe cloud demo)
- **Backend API:** FastAPI, Uvicorn, Pydantic v2, pydantic-settings, HTTPX
- **AI Orchestration:** Ollama REST API (`/api/tags`, `/api/chat`) + Deterministic Fallback Planner + TTL Session Cache
- **Hardware Telemetry:** `lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, `uname`, `/proc/meminfo`, `/proc/cpuinfo`, `/etc/os-release`, `/sys/class/dmi/id/`, `/sys/block/`
- **Testing & Linting:** Pytest, pytest-asyncio, Streamlit `AppTest`, Ruff, Playwright (evidence automation)

## 5. Architecture

```text
User
  └─▶ Streamlit UI (frontend/app.py)
        └─▶ FastAPI Backend (backend/main.py)
              └─▶ AI Orchestrator (Ollama / Deterministic Fallback)
                    └─▶ Validated Tool Registry (extra="forbid" + TTL Cache)
                          └─▶ Security Policy & Safe Executor (shell=False, allowlist)
                                └─▶ Linux Hardware Inspection Engine (parsers + /proc + /sys)
                                      └─▶ Structured JSON ─▶ Grounded Response + Provenance
```

## 6. Security Measures

- **Strict Command & Argument Allowlist**: Only `lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, and `uname` with fixed argument tuples are allowed (`backend/security/policy.py`).
- **No Shell Execution**: Every subprocess call uses `subprocess.run(..., shell=False)` with resolved binary paths (`shutil.which()`), 5s timeouts, and 512 KiB output caps.
- **No Privilege Escalation**: `sudo`, `su`, `pkexec`, `doas`, shells, and destructive binaries are explicitly blocked.
- **Prompt Injection Defense**: User prompts and untrusted hardware metadata strings (DMI vendor/product names, disk labels) are sanitized before LLM exposure (`backend/security/sanitizer.py`).
- **Argument Validation**: `HardwareToolArgs` uses `ConfigDict(extra="forbid")`, preventing tool arguments from ever becoming commands or file paths.

## 7. Test Results

- **Pytest Suite:** 32 automated tests pass across unit parsers, security injection/allowlist checks, AI orchestration & fallback, FastAPI endpoints, local Streamlit UI, and the Streamlit Cloud demo entrypoint (`tests/`).
- **Linter:** `ruff check .` passes with 0 errors.

## 8. Setup Instructions

### Local Full Stack (Ubuntu / Linux / Windows Dev)
```bash
git clone https://github.com/akash-mondal-1/specsage-ai.git
cd specsage-ai
python3 -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env

# Start FastAPI backend
uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Start Streamlit frontend (new terminal)
streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

### Safe Public Cloud Demo (Streamlit Community Cloud)
- Repository: `akash-mondal-1/specsage-ai`, Branch: `main`, Main file path: `streamlit_app.py`.
- Runs strictly in read-only simulated demo mode (`CloudDemoClient`) with zero host shell execution or private machine exposure.

## 9. Demo Instructions

- Automated evidence artifacts (stored locally under `submission/evidence/`):
  - Screenshots: `submission/evidence/screenshots/01-dashboard.png` through `06-about-architecture.png`
  - Video: `submission/evidence/specsage-demo.webm`
- Narrate using [DEMO-SCRIPT.md](DEMO-SCRIPT.md) when presenting or recording with voiceover.

## 10. Known Limitations

1. **Windows Development Host**: On native Windows without Linux utilities, live mode honestly reports `unavailable` for Linux-only tools; Demo Mode provides a clearly badged simulated Linux profile.
2. **WSL2 Hardware Visibility**: WSL2 runs inside a Hyper-V utility VM, hiding physical motherboard DMI, SO-DIMM slots, and bare-metal GPU/NVMe controllers.
3. **`dmidecode` Privileges**: Reading physical DIMM slots and maximum supported RAM requires `root`/`CAP_SYS_RAWIO`; non-root execution falls back safely to `/proc/meminfo` and marks upgradeability as `insufficient_evidence`.
4. **Ollama Availability**: If Ollama (`qwen2.5:3b-instruct`) is not running locally on port `11434`, SpecSage AI transparently discloses this and uses its `DeterministicPlanner`.
