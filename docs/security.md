# SpecSage AI — Security Design

## Threat Model & Mitigations

| Threat | Mitigation in SpecSage AI |
|---|---|
| Arbitrary command execution via LLM | LLM has no shell tool. Only 7 structured Python hardware tools exist in `ToolRegistry`. |
| Shell injection (`; rm -rf`, `$(...)`, pipes) | `subprocess.run(..., shell=False)` with resolved binary path (`shutil.which`) and exact argument tuple allowlists. |
| Privilege escalation (`sudo`, `pkexec`, `doas`) | Explicitly listed in `PRIVILEGE_ESCALATION_COMMANDS` and rejected before execution. |
| Prompt injection via user input or DMI strings | `sanitize_user_prompt` and `sanitize_untrusted_text` strip control chars, neutralize role tags, and flag override attempts. |
| Tool argument smuggling | `HardwareToolArgs` uses `ConfigDict(extra="forbid")`; unknown keys or metacharacters raise `SecurityViolationError`. |
| Resource exhaustion / hung utilities | Enforced `COMMAND_TIMEOUT_SECONDS` (default 5s) and `MAX_COMMAND_OUTPUT_BYTES` (default 512 KiB). |
| Hallucinated hardware specifications | Strict grounding prompt + structured JSON tool responses with explicit `collection_status` and `insufficient_evidence` states. |
