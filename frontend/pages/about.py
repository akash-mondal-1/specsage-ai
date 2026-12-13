"""About page: product overview, architecture diagram, stack, and developer docs."""

import streamlit as st


def render_about() -> None:
    """Render product architecture, tech stack, and API documentation."""
    st.subheader("About SpecSage AI")

    st.markdown(
        """
**SpecSage AI** (*Your Laptop. Its Hardware. Explained by AI.*) is a local AI-powered Linux Hardware Q&A Assistant
that grounds every answer in genuine system inspection telemetry.

### Architecture Pipeline
```
User
  └─▶ Streamlit Chat & Dashboard UI (frontend/app.py)
        └─▶ FastAPI REST Backend (backend/main.py)
              └─▶ AI Orchestrator & Fallback Planner (backend/ai/)
                    └─▶ Validated Tool Registry (backend/ai/tool_registry.py)
                          └─▶ Security Executor & Allowlist (backend/security/)
                                └─▶ Linux Inspection Engine (backend/hardware/)
                                      └─▶ Structured JSON ─▶ Grounded AI Answer
```

### Technology Stack
- **Frontend:** Streamlit (Dark Technical Theme)
- **Backend:** FastAPI, Uvicorn, Pydantic v2, pydantic-settings
- **AI Engine:** Local Ollama (`/api/chat` tool calling, default `qwen2.5:3b-instruct`) + Deterministic Fallback Planner
- **Linux Inspection:** `lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, `/proc/meminfo`, `/proc/cpuinfo`, `/sys/class/dmi/id/`, `/sys/block/`
- **Testing:** Pytest with mocked Linux utilities & procfs/sysfs fixtures

### FastAPI Endpoints
| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health, OS/WSL detection, and Ollama status |
| `GET` | `/api/v1/hardware/overview` | Aggregated OS, CPU, RAM, GPU, Storage, and Motherboard snapshot |
| `GET` | `/api/v1/hardware/cpu` | CPU model, cores, threads, clocks, caches |
| `GET` | `/api/v1/hardware/memory` | Installed vs visible vs available RAM, slots, upgrade evidence |
| `GET` | `/api/v1/hardware/gpu` | PCIe GPUs and active kernel drivers |
| `GET` | `/api/v1/hardware/storage` | Disks, SSD/HDD media types, confirmed NVMe status |
| `GET` | `/api/v1/hardware/motherboard` | Baseboard, laptop product model, BIOS details |
| `GET` | `/api/v1/system/capabilities` | Available utilities, procfs/sysfs readability, Ollama models |
| `POST` | `/api/v1/chat` | Multi-turn hardware Q&A with tool provenance |

### WSL2 Hardware Visibility Notes
Inside Windows Subsystem for Linux (WSL2), Linux runs inside a lightweight Hyper-V utility VM. As a result:
- `lscpu` and `/proc/meminfo` accurately report the CPU and memory allocated to WSL2.
- `dmidecode`, `/sys/class/dmi/id/`, and bare-metal `lspci` often cannot see the host laptop's physical motherboard, SO-DIMM slots, or raw NVMe controller.
- SpecSage AI detects WSL2 automatically and explains these virtualization boundaries honestly.
        """
    )
