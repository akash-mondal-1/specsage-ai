# SpecSage AI — Demo Speaking Script (~3–4 Minutes)

Use this script alongside `submission/evidence/specsage-demo.webm` or during a live walkthrough.

---

### [0:00 – 0:25] Introduction & Problem
> "Hi, I'm presenting **SpecSage AI** — *Your Laptop. Its Hardware. Explained by AI.*
> General AI chatbots can't inspect your real Linux laptop and often hallucinate hardware specs, while giving an LLM raw shell access is dangerous. SpecSage AI solves both problems using a strict read-only inspection engine, an allowlisted security layer, and tool-grounded AI."

### [0:25 – 0:55] Main Dashboard (Live vs. Simulated Demo Mode)
> "Here on the **Dashboard**, you can see SpecSage AI detects the current host honestly—it never fabricates hardware values. When previewing on a non-Linux machine, we can toggle **Demo Mode**, which clearly badges all telemetry as `[SIMULATED DEMO DATA]`.
> Notice the technical accuracy: Memory distinguishes **16.0 GiB installed physical RAM** from **15.2 GiB kernel-visible RAM** and **9.8 GiB currently available RAM**, while Storage explicitly confirms **NVMe** rather than assuming every SSD is NVMe."

### [0:55 – 1:40] AI Assistant — Overview & RAM Q&A
> "Let's switch to the **AI Assistant**. Because Ollama isn't running in this Windows environment, SpecSage AI transparently activates its **Deterministic Tool Planner**, executing the exact same validated tools as Ollama (`qwen2.5:3b-instruct`).
> First, I'll ask: **'Give me an overview of this computer.'**
> SpecSage invokes `get_system_overview`, collects structured JSON across OS, CPU, RAM, GPU, storage, and motherboard, and renders a grounded summary with source citations.
> Next, I'll ask: **'How much RAM is installed?'** — triggering `get_memory_info`."

### [1:40 – 2:10] Follow-Up & Evidence Provenance
> "Now let's test conversational context with a follow-up: **'What evidence supports that answer?'**
> SpecSage resolves the follow-up to the memory context, reuses the cached telemetry (`status: cached`) instead of re-scanning unnecessarily, and exposes the exact evidence trace: `/proc/meminfo`, `free`, and `dmidecode -t memory` showing 1 of 2 SO-DIMM slots occupied and 64 GiB max supported capacity."

### [2:10 – 2:45] System Inspector & Security Design
> "In **System Inspector**, administrators can audit every allowlisted binary resolved via `shutil.which()`, check `/proc` and `/sys` readability, and inspect the raw JSON returned by any endpoint.
> On **Security & Privacy**, SpecSage enforces `subprocess.run(..., shell=False)`, blocks `sudo` and shells, validates tool schemas with `extra='forbid'`, sanitizes untrusted DMI strings against prompt injection, and explains why `dmidecode` requires root privileges while safely falling back to `/sys/class/dmi/id/`."

### [2:45 – 3:20] Architecture, Tests & Closing
> "Finally, on **About**, we see the full pipeline—Streamlit UI to FastAPI backend to AI Orchestrator to the Security & Linux Inspection layers—and our REST endpoints.
> All 32 automated tests pass across parsers, security injection/allowlist blocks, AI orchestration, FastAPI endpoints, and Streamlit UI rendering, with zero Ruff lint errors. Thank you for watching!"
