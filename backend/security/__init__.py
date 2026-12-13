"""Security layer for SpecSage AI: allowlists, sanitization, and safe execution."""

from backend.security.executor import CommandResult, SafeCommandExecutor, SafeFileReader
from backend.security.policy import (
    ALLOWED_COMMANDS,
    ALLOWED_READ_PREFIXES,
    PRIVILEGE_ESCALATION_COMMANDS,
    SecurityViolationError,
    validate_command_and_args,
    validate_read_path,
)
from backend.security.sanitizer import (
    detect_prompt_injection,
    sanitize_tool_arguments,
    sanitize_untrusted_text,
    sanitize_user_prompt,
)

__all__ = [
    "ALLOWED_COMMANDS",
    "ALLOWED_READ_PREFIXES",
    "PRIVILEGE_ESCALATION_COMMANDS",
    "SecurityViolationError",
    "CommandResult",
    "SafeCommandExecutor",
    "SafeFileReader",
    "validate_command_and_args",
    "validate_read_path",
    "detect_prompt_injection",
    "sanitize_tool_arguments",
    "sanitize_untrusted_text",
    "sanitize_user_prompt",
]
