# SpecSage AI — Architecture Overview

## End-to-End Flow

```mermaid
flowchart LR
    U[User] --> UI[Streamlit Chat & Dashboard UI]
    UI -->|HTTP / JSON| API[FastAPI Backend]
    API --> ORCH[AI Orchestrator]
    ORCH -->|Tool Schemas| OLLAMA[Local Ollama / Qwen2.5 3B Instruct]
    ORCH -->|Offline Fallback| PLAN[Deterministic Tool Planner]
    OLLAMA -->|Tool Calls| REG[Validated Tool Registry]
    PLAN -->|Tool Calls| REG
    REG --> SEC[Security Policy & Safe Executor]
    SEC -->|shell=False, Allowlist| INSP[Linux Hardware Inspection Engine]
    INSP -->|Structured JSON| REG
    REG --> ORCH
    ORCH -->|Grounded Response + Provenance| UI
```

## Layer Responsibilities

1. **Frontend (`frontend/`)**: Dark technical dashboard with 5 views (Dashboard, AI Assistant, System Inspector, Security & Privacy, About).
2. **Backend API (`backend/api/`)**: FastAPI REST routes with Pydantic v2 validation, health checks, and capability reporting.
3. **AI Orchestration (`backend/ai/`)**: Tool registry, session cache, local Ollama client, and deterministic fallback planner.
4. **Security Layer (`backend/security/`)**: Strict command/argument allowlists, `shell=False` execution, path validation, and prompt-injection sanitization.
5. **Hardware Inspection (`backend/hardware/`)**: Pure output parsers + read-only collectors for `lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, `/proc/*`, and `/sys/*`.
