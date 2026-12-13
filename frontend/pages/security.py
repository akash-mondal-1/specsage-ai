"""Security & Privacy page detailing SpecSage AI's defensive architecture."""

import streamlit as st


def render_security() -> None:
    """Render security guarantees, allowlist boundaries, and permission explanations."""
    st.subheader("Security & Privacy Architecture")

    st.markdown(
        """
SpecSage AI is designed from the ground up as a **strictly read-only, local-first hardware assistant**.
Unlike general coding agents, the LLM never gets shell access and can never execute arbitrary commands.

### 1. Strict Command Allowlist & `shell=False`
- Only six read-only inspection binaries are allowlisted: `lscpu`, `free`, `lsblk`, `lspci`, `dmidecode`, and `uname`.
- Every invocation uses `subprocess.run(..., shell=False)` with resolved executable paths (`shutil.which()`) and exact argument-profile matching.
- Privilege-escalation binaries (`sudo`, `su`, `pkexec`, `doas`) and shells (`bash`, `sh`, `python`, `powershell`) are explicitly blocked.
- Every command enforces a strict execution timeout (default `5.0s`) and output byte cap (`512 KiB`).

### 2. Local Execution & Offline Ollama Privacy
- Hardware telemetry is parsed locally on your machine and never transmitted to external cloud APIs.
- No paid API keys are required.
- When **Ollama** (`qwen2.5:3b-instruct` or another pulled local model) is running at `http://127.0.0.1:11434`, all inference stays 100% offline.
- When Ollama is offline, SpecSage AI automatically switches to its **Deterministic Local Planner**, which runs the exact same validated tools without external network calls.

### 3. Prompt Injection & Untrusted Data Defense
- User prompts and hardware strings (such as DMI vendor names or disk labels) are sanitized and checked for prompt-injection and shell metacharacter payloads.
- Tool arguments from the AI are validated against strict Pydantic schemas (`extra="forbid"`), preventing tool arguments from becoming commands or paths.
- System instructions and `<hardware_telemetry_data>` are strictly separated so maliciously crafted strings in SMBIOS/disk metadata cannot hijack assistant behavior.

### 4. `dmidecode` Privileges & Non-Root Alternatives
- Reading raw SMBIOS tables via `dmidecode` (for physical DIMM slot counts and maximum supported RAM) typically requires `root` / `CAP_SYS_RAWIO` access to `/sys/firmware/dmi/tables/smbios_entry_point` or `/dev/mem`.
- **SpecSage AI never triggers automatic `sudo` or privilege escalation.**
- If `dmidecode` returns *Permission Denied*, SpecSage AI falls back to non-root interfaces (`/proc/meminfo`, `free -b`, `/sys/class/dmi/id/*`) and honestly reports that physical slot counts and max supported RAM are unconfirmed rather than guessing.
        """
    )
