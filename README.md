# SpecSage AI

**Your Laptop. Its Hardware. Explained by AI.**

SpecSage AI is a local-first, read-only AI-powered Linux Hardware Q&A Assistant. Ask natural-language questions about your laptop's CPU, RAM, GPU, NVMe SSDs, or motherboard and receive strictly evidence-backed answers grounded in real Linux system inspection—never hallucinated specifications.

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Solution Overview](#solution-overview)
- [Features](#features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Installation Instructions](#installation-instructions)
- [Ubuntu & WSL2 Setup](#ubuntu--wsl2-setup)
- [Ollama Installation & Model Setup](#ollama-installation--model-setup)
- [Running the Application](#running-the-application)
- [API Documentation](#api-documentation)
- [Security Design](#security-design)
- [Tool-Calling Workflow](#tool-calling-workflow)
- [Limitations & WSL2 Hardware Visibility](#limitations--wsl2-hardware-visibility)
- [Screenshots](#screenshots)
- [Testing Instructions](#testing-instructions)
- [Future Improvements](#future-improvements)

---

## Problem Statement

Checking laptop hardware details on Linux typically requires knowing multiple CLI utilities (`lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`) and reading `/proc` or `/sys` interfaces—and interpreting subtle distinctions like *installed physical RAM vs. kernel-visible RAM vs. available RAM*, or *SATA SSD vs. confirmed NVMe*. General LLM chatbots cannot inspect your actual machine and often invent plausible-sounding specifications, while naive AI agents that execute arbitrary shell commands introduce severe security risks.

## Solution Overview

SpecSage AI bridges natural-language hardware Q&A and safe system observability:

1. **Read-Only Hardware Inspection Engine** probes genuine Linux interfaces (`lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, `/proc/meminfo`, `/proc/cpuinfo`, `/sys/class/dmi/id/`, `/sys/block/`) and returns structured JSON with provenance and collection status.
2. **Hardened Security Layer** enforces a strict command/argument allowlist, `subprocess.run(..., shell=False)`, execution timeouts, output byte limits, prompt-injection sanitization, and zero privilege escalation.
3. **AI Orchestrator** integrates local **Ollama** (`qwen2.5:3b-instruct` by default) with validated multi-step tool calling, conversational context, and a **Deterministic Fallback Planner** when Ollama is offline.
4. **FastAPI Backend + Streamlit Dark Technical UI** deliver both a clean REST API and a polished interactive dashboard and chat experience.

---

## Features

- **7 Independent Inspection Tools**: `get_cpu_info`, `get_memory_info`, `get_gpu_info`, `get_storage_info`, `get_motherboard_info`, `get_os_info`, and `get_system_overview`.
- **Zero-Hallucination Grounding**: Missing utilities, permission errors (such as non-root `dmidecode`), and non-Linux environments are reported honestly—unavailable fields remain `null` and are never fabricated.
- **Technical Accuracy Guarantees**:
  - Distinguishes **installed physical RAM** (SMBIOS/DIMMs), **kernel-visible total RAM** (`MemTotal`), and **currently available RAM** (`MemAvailable`).
  - Distinguishes **detected storage media** (`SSD` / `HDD`) from **confirmed NVMe interface** (`nvme_confirmed` with explicit evidence).
  - Only reports **maximum supported RAM** and **free slots** when SMBIOS evidence is confirmed.
- **Local AI + Deterministic Fallback**: Works 100% locally with Ollama (`qwen2.5:3b-instruct`) or seamlessly falls back to a rule-based planner executing the exact same safe tools—no paid API keys required.
- **Multi-Turn Follow-Ups & Telemetry Caching**: Reuses collected hardware snapshots within TTL across follow-up questions (e.g. *"How much RAM do I have?"* → *"Can I upgrade it?"*).
- **Explicit Demo Mode**: Optional simulated Linux laptop dataset (`SPECSAGE_DEMO_MODE=true` or UI toggle) clearly badged as `[SIMULATED DEMO DATA]` for previewing on non-Linux machines, strictly disabled by default.

---

## System Architecture

```mermaid
flowchart LR
    U[User] --> UI[Streamlit Chat & Dashboard UI]
    UI -->|REST / JSON| API[FastAPI Backend]
    API --> ORCH[AI Tool Planner / Orchestrator]
    ORCH -->|Tool Schemas| LLM[Local Ollama - Qwen2.5 3B Instruct]
    ORCH -->|Offline Fallback| FB[Deterministic Tool Planner]
    LLM -->|Validated Tool Calls| REG[Tool Registry & Session Cache]
    FB -->|Validated Tool Calls| REG
    REG --> SEC[Security Policy & Safe Executor]
    SEC -->|shell=False, Allowlist| INSP[Linux Inspection Tools]
    INSP -->|Structured JSON| REG
    REG --> ORCH
    ORCH -->|Grounded Response + Provenance| UI
```

---

## Technology Stack

- **Backend**: Python 3.11+, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, HTTPX
- **AI Runtime**: Local Ollama (`/api/chat` tool calling, default `qwen2.5:3b-instruct`) + Deterministic Fallback Planner
- **Frontend**: Streamlit (Dark Technical Dashboard theme)
- **Linux Telemetry**: `lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, `/proc/meminfo`, `/proc/cpuinfo`, `/sys/class/dmi/id/`, `/sys/block/`
- **Testing & Linting**: Pytest, pytest-asyncio, FastAPI TestClient, Ruff

---

## Project Structure

```text
specsage-ai/
├── backend/
│   ├── ai/
│   │   ├── fallback_planner.py   # Deterministic offline tool planner
│   │   ├── ollama_client.py      # Local Ollama HTTP client (/api/tags, /api/chat)
│   │   ├── orchestrator.py       # Multi-step AI tool-calling loop & grounding
│   │   ├── session_store.py      # Conversation history & hardware cache
│   │   └── tool_registry.py      # Validated tool registry (extra="forbid")
│   ├── api/
│   │   └── routes.py             # FastAPI REST endpoints
│   ├── core/
│   │   ├── config.py             # Environment settings
│   │   └── logging.py            # Structured logging
│   ├── hardware/
│   │   ├── demo_data.py          # Explicit simulated Linux preview dataset
│   │   ├── inspector.py          # Hardware inspection engine
│   │   └── parsers.py            # Deterministic output parsers
│   ├── schemas/                  # Pydantic v2 models (hardware, chat, system)
│   ├── security/
│   │   ├── executor.py           # SafeCommandExecutor (shell=False) & SafeFileReader
│   │   ├── policy.py             # Strict command, arg & path allowlists
│   │   └── sanitizer.py          # Prompt injection & untrusted text sanitization
│   └── main.py                   # FastAPI app entrypoint
├── frontend/
│   ├── pages/                    # Dashboard, AI Assistant, System Inspector, Security, About
│   ├── api_client.py             # Backend REST client
│   ├── app.py                    # Streamlit entrypoint
│   └── styles.py                 # Dark technical UI styling
├── docs/                         # Architecture, security, and demo recording guides
├── scripts/                      # Startup & Linux environment check scripts
├── tests/                        # Pytest suite with mocked Linux outputs
├── .env.example
├── .gitignore
├── LICENSE
├── pyproject.toml
└── requirements.txt
```

---

## Installation Instructions

```bash
git clone https://github.com/akash-mondal-1/specsage-ai.git
cd specsage-ai

python3 -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

cp .env.example .env
```

---

## Ubuntu & WSL2 Setup

On Ubuntu / Debian laptops, install the standard hardware inspection packages if any are missing:

```bash
sudo apt update
sudo apt install -y util-linux procps pciutils dmidecode python3-venv
```

Verify available utilities and `/proc` / `/sys` readability:

```bash
bash scripts/check_linux_env.sh
```

> **Note on `dmidecode` without `root`**: SpecSage AI **never** runs `sudo` automatically. Running the backend as a standard non-root user safely reads `/proc/meminfo`, `/proc/cpuinfo`, `lscpu`, `free`, `lsblk`, `lspci`, and `/sys/class/dmi/id/`. Physical SO-DIMM slot counts and maximum supported RAM from `dmidecode -t memory` will only appear if the user explicitly grants read access to SMBIOS tables or runs the inspection service in an environment where `dmidecode` is permitted.

---

## Ollama Installation & Model Setup

Install Ollama locally on Linux/WSL2:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Start Ollama and pull the default model (`qwen2.5:3b-instruct`):

```bash
ollama serve
ollama pull qwen2.5:3b-instruct
```

To use a different local tool-capable model, update `OLLAMA_MODEL` in `.env` or enter the model tag directly in the **AI Assistant** page.

---

## Running the Application

### 1. Start the FastAPI Backend

```bash
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Interactive Swagger docs are available at `http://127.0.0.1:8000/docs`.

### 2. Start the Streamlit Frontend

```bash
streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Open `http://127.0.0.1:8501` in your browser.

### 3. Safe Public Cloud Demo (Streamlit Community Cloud)

For safe hosted previews without exposing host machine hardware or running arbitrary commands, SpecSage AI includes a standalone entrypoint at [streamlit_app.py](streamlit_app.py) backed by `CloudDemoClient` (`frontend/cloud_demo_client.py`):

- **Repository:** `akash-mondal-1/specsage-ai`
- **Branch:** `main`
- **Main file path:** `streamlit_app.py`

In this cloud entrypoint, telemetry is strictly locked to the clearly badged `[SIMULATED DEMO DATA]` Linux laptop profile and uses the deterministic fallback planner—never inspecting the visitor's physical laptop or the hosting container. Local `frontend/app.py` + `backend/main.py` keep Demo Mode **off** by default.

---

## API Documentation

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Service health, host OS, WSL2 status, and Ollama availability |
| `GET` | `/api/v1/hardware/overview` | Full aggregated OS, CPU, RAM, GPU, Storage, and Motherboard snapshot |
| `GET` | `/api/v1/hardware/cpu` | CPU model, cores, threads, clocks, caches, flags |
| `GET` | `/api/v1/hardware/memory` | Installed vs visible vs available RAM, swap, slots, upgrade evidence |
| `GET` | `/api/v1/hardware/gpu` | PCIe GPUs and kernel drivers via `lspci` |
| `GET` | `/api/v1/hardware/storage` | Disks, SSD/HDD detection, confirmed NVMe status, mountpoints |
| `GET` | `/api/v1/hardware/motherboard` | Baseboard, laptop product model, and BIOS details |
| `GET` | `/api/v1/system/capabilities` | Tool availability (`shutil.which`), path readability, Ollama models |
| `POST` | `/api/v1/chat` | Natural-language hardware Q&A with tool execution trace |
| `DELETE` | `/api/v1/chat/{session_id}` | Clear conversation history and cached hardware telemetry |

Example `POST /api/v1/chat` payload:

```json
{
  "message": "How much RAM do I have and can I upgrade it?",
  "mode": "auto",
  "force_refresh": false
}
```

---

## Security Design

- **Strict Command Allowlist**: Only `lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, and `uname` with fixed argument profiles are permitted.
- **No Shell Execution**: `subprocess.run(..., shell=False)` with resolved binary paths (`shutil.which()`), timeouts, and output byte caps.
- **No Privilege Escalation**: `sudo`, `su`, `pkexec`, `doas`, shells, and destructive utilities are blocked in `backend/security/policy.py`.
- **Prompt Injection Defense**: User inputs and untrusted hardware metadata strings (DMI fields, disk labels) are sanitized, role tags are stripped, and tool arguments are validated with `ConfigDict(extra="forbid")`.

See [docs/security.md](docs/security.md) for the full threat model.

---

## Tool-Calling Workflow

1. User asks a question in Streamlit → `POST /api/v1/chat`.
2. `sanitize_user_prompt()` normalizes input and flags any prompt-injection patterns.
3. If Ollama is online (`mode="auto"` or `"ollama"`), the orchestrator sends the strict grounding system prompt, bounded chat history, and the 7 registered JSON tool schemas to `/api/chat`.
4. Each `tool_call` emitted by the model is validated by `ToolRegistry.execute_tool()`. Unapproved tool names or invalid arguments are blocked and recorded.
5. Validated hardware telemetry is checked against the session TTL cache or collected live via `HardwareInspector`, wrapped in structured JSON (`hardware_telemetry_data`), and returned to the model for the final grounded response.
6. If Ollama is offline (`mode="auto"` or `"fallback"`), `DeterministicPlanner` selects and runs the exact same safe tools and synthesizes an evidence-backed response.

---

## Limitations & WSL2 Hardware Visibility

- **WSL2 Virtualization Boundary**: Inside Windows Subsystem for Linux (WSL2), Linux runs in a Hyper-V utility VM. `lscpu` and `/proc/meminfo` reflect WSL2-allocated CPU/RAM, whereas bare-metal SMBIOS (`dmidecode`, `/sys/class/dmi/id/`), physical SO-DIMM slots, host laptop motherboard model, and bare-metal PCIe GPU/NVMe controllers are typically hidden or virtualized. SpecSage AI detects WSL2 automatically and surfaces clear notices.
- **`dmidecode` Permissions**: Reading physical DIMM slots and max supported RAM requires SMBIOS table read access (`root` or `CAP_SYS_RAWIO`). Without elevated privileges, SpecSage AI reports kernel-visible and available RAM from `/proc/meminfo` and marks upgradeability as `insufficient_evidence`.
- **Non-Linux Hosts**: Running natively on Windows or macOS without WSL2 cannot execute Linux utilities; live endpoints honestly report `unavailable`, while an explicit **Demo Mode (Simulated)** toggle is provided for UI evaluation.

---

## Screenshots

Screenshots captured from live local verification are stored in `docs/screenshots/` (when generated) and demonstrated across the 5 main views:

1. **Dashboard** — CPU, RAM, GPU, Storage, Motherboard, and OS cards with collection status badges.
2. **AI Assistant** — Natural-language chat with quick-ask chips, tool execution traces, and engine badges.
3. **System Inspector** — Command availability matrix (`shutil.which`), `/proc`/`/sys` readability, and raw JSON explorer.
4. **Security & Privacy** — Allowlist, `shell=False`, prompt injection, and `dmidecode` permission documentation.
5. **About** — Architecture pipeline and API reference.

---

## Testing Instructions

Run the complete Pytest suite (uses mocked Linux command outputs and `/proc`/`/sys` fixtures so tests run on Linux, WSL2, macOS, and Windows):

```bash
pytest -v
```

Run linter checks:

```bash
ruff check .
```

---

## Future Improvements

- Optional eBPF / `hwmon` thermal & battery health read-only telemetry tools.
- Support for `nvidia-smi` / `rocm-smi` allowlisted read-only VRAM & driver metrics when present.
- Exportable Markdown / JSON hardware diagnostic bundle for IT support tickets.
- Streaming token responses in the Streamlit AI Assistant UI.

---

## License

MIT License — see [LICENSE](LICENSE).
