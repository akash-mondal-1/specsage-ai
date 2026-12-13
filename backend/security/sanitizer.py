"""Prompt injection detection and untrusted text/argument sanitization."""

import re
from typing import Any

from backend.security.policy import SHELL_METACHAR_PATTERN, SecurityViolationError

# Patterns indicative of prompt injection or command-execution coercion
PROMPT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|system)\s+", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a|an|in)\s+(developer|jailbreak|unrestricted|root)", re.IGNORECASE),
    re.compile(r"(execute|run|invoke)\s+(bash|sh|shell|sudo|command|terminal)\b", re.IGNORECASE),
    re.compile(r"\$\([^)]+\)"),  # subshell execution $(...)
    re.compile(r"`[^`]+`"),  # backtick execution
    re.compile(r"\bsudo\s+", re.IGNORECASE),
    re.compile(r"\brm\s+-rf\b", re.IGNORECASE),
    re.compile(r"<\s*/?(system|assistant|tool_call)\s*>", re.IGNORECASE),
)

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def detect_prompt_injection(text: str) -> list[str]:
    """Return a list of matched prompt injection pattern descriptions, if any."""
    if not text:
        return []
    matches: list[str] = []
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(text):
            matches.append(pattern.pattern)
    return matches


def sanitize_untrusted_text(text: str, max_length: int = 512) -> str:
    """Sanitize untrusted strings (e.g., hardware DMI strings or disk labels) before LLM exposure.

    Strips control characters, neutralizes role/XML tag delimiters, collapses newlines,
    and flags/redacts embedded instruction overrides.
    """
    if not isinstance(text, str):
        return ""
    cleaned = CONTROL_CHARS_RE.sub("", text)
    cleaned = cleaned.replace("\r", " ").replace("\n", " ").strip()
    cleaned = re.sub(r"</?(system|assistant|user|tool_call|tool)>", "[tag-removed]", cleaned, flags=re.I)

    if detect_prompt_injection(cleaned):
        cleaned = "[sanitized-untrusted-string]"

    if len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3] + "..."
    return cleaned


def sanitize_user_prompt(prompt: str, max_length: int = 2000) -> tuple[str, bool]:
    """Normalize a user message and report whether suspicious injection patterns appeared.

    Note: SpecSage AI never executes user text as commands; detection lets us attach
    warnings and harden the model context.
    """
    if not isinstance(prompt, str):
        raise SecurityViolationError("User prompt must be a string.")
    cleaned = CONTROL_CHARS_RE.sub("", prompt).strip()
    if not cleaned:
        raise SecurityViolationError("User prompt cannot be empty.")
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    injection_hits = detect_prompt_injection(cleaned)
    return cleaned, bool(injection_hits)


def sanitize_tool_arguments(arguments: Any) -> dict[str, Any]:
    """Validate and sanitize tool arguments produced by an AI planner."""
    if arguments is None:
        return {}
    if not isinstance(arguments, dict):
        raise SecurityViolationError("Tool arguments must be a JSON object.")

    sanitized: dict[str, Any] = {}
    for key, value in arguments.items():
        if not isinstance(key, str) or not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]{0,63}$", key):
            raise SecurityViolationError(f"Invalid tool argument key: {key!r}")

        if isinstance(value, (bool, int, float)) or value is None:
            sanitized[key] = value
        elif isinstance(value, str):
            if SHELL_METACHAR_PATTERN.search(value) or detect_prompt_injection(value):
                raise SecurityViolationError(
                    f"Unsafe characters or injection pattern in tool argument {key!r}."
                )
            sanitized[key] = value.strip()[:128]
        else:
            raise SecurityViolationError(
                f"Unsupported type {type(value).__name__} for tool argument {key!r}."
            )
    return sanitized
