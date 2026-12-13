"""Hardened subprocess execution and read-only file access for Linux inspection."""

import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.security.policy import (
    SecurityViolationError,
    validate_command_and_args,
    validate_read_path,
)

logger = get_logger(__name__)


@dataclass
class CommandResult:
    """Structured result from executing an allowlisted read-only command."""

    command: str
    args: list[str]
    resolved_path: str | None
    returncode: int | None
    stdout: str
    stderr: str
    available: bool
    timed_out: bool = False
    permission_denied: bool = False
    truncated: bool = False
    duration_ms: float = 0.0
    error: str | None = None


class SafeCommandExecutor:
    """Executes strictly allowlisted Linux inspection commands with shell=False."""

    def __init__(
        self,
        timeout_seconds: float | None = None,
        max_output_bytes: int | None = None,
    ) -> None:
        settings = get_settings()
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.command_timeout_seconds
        )
        self.max_output_bytes = (
            max_output_bytes if max_output_bytes is not None else settings.max_command_output_bytes
        )

    @staticmethod
    def which(command: str) -> str | None:
        """Resolve an allowlisted command path using shutil.which()."""
        from backend.security.policy import ALLOWED_COMMANDS, PRIVILEGE_ESCALATION_COMMANDS

        if command in PRIVILEGE_ESCALATION_COMMANDS or command not in ALLOWED_COMMANDS:
            raise SecurityViolationError(f"Command {command!r} is not allowlisted.")
        return shutil.which(command)

    def run(self, command: str, args: list[str] | None = None) -> CommandResult:
        """Validate and run an allowlisted command without shell interpretation."""
        clean_cmd, clean_args = validate_command_and_args(command, args or [])
        resolved = shutil.which(clean_cmd)
        if not resolved:
            return CommandResult(
                command=clean_cmd,
                args=clean_args,
                resolved_path=None,
                returncode=None,
                stdout="",
                stderr="",
                available=False,
                error=f"Utility '{clean_cmd}' is not installed or not in PATH.",
            )

        start = time.perf_counter()
        try:
            # Minimal sanitized environment to avoid locale/LD_PRELOAD surprises
            safe_env = {
                "PATH": os.environ.get("PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"),
                "LC_ALL": "C",
                "LANG": "C",
            }
            completed = subprocess.run(
                [resolved, *clean_args],
                shell=False,
                capture_output=True,
                timeout=self.timeout_seconds,
                check=False,
                env=safe_env,
            )
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)

            raw_stdout = completed.stdout or b""
            raw_stderr = completed.stderr or b""
            truncated = False
            if len(raw_stdout) > self.max_output_bytes:
                raw_stdout = raw_stdout[: self.max_output_bytes]
                truncated = True
            if len(raw_stderr) > self.max_output_bytes:
                raw_stderr = raw_stderr[: self.max_output_bytes]

            stdout_text = raw_stdout.decode("utf-8", errors="replace")
            stderr_text = raw_stderr.decode("utf-8", errors="replace")

            perm_denied = self._looks_like_permission_error(completed.returncode, stderr_text)
            error_msg = None
            if perm_denied:
                error_msg = (
                    stderr_text.strip()
                    or f"Permission denied running '{clean_cmd}' (exit code {completed.returncode})."
                )
            elif completed.returncode != 0:
                error_msg = (
                    stderr_text.strip()
                    or f"Command '{clean_cmd}' exited with status {completed.returncode}."
                )

            return CommandResult(
                command=clean_cmd,
                args=clean_args,
                resolved_path=resolved,
                returncode=completed.returncode,
                stdout=stdout_text,
                stderr=stderr_text,
                available=True,
                timed_out=False,
                permission_denied=perm_denied,
                truncated=truncated,
                duration_ms=duration_ms,
                error=error_msg,
            )
        except subprocess.TimeoutExpired:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            logger.warning("Command timed out: %s %s", clean_cmd, clean_args)
            return CommandResult(
                command=clean_cmd,
                args=clean_args,
                resolved_path=resolved,
                returncode=None,
                stdout="",
                stderr="",
                available=True,
                timed_out=True,
                duration_ms=duration_ms,
                error=f"Command '{clean_cmd}' timed out after {self.timeout_seconds}s.",
            )
        except PermissionError as exc:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return CommandResult(
                command=clean_cmd,
                args=clean_args,
                resolved_path=resolved,
                returncode=None,
                stdout="",
                stderr="",
                available=True,
                permission_denied=True,
                duration_ms=duration_ms,
                error=f"Permission denied executing '{clean_cmd}': {exc}",
            )
        except OSError as exc:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return CommandResult(
                command=clean_cmd,
                args=clean_args,
                resolved_path=resolved,
                returncode=None,
                stdout="",
                stderr="",
                available=False,
                duration_ms=duration_ms,
                error=f"Failed to execute '{clean_cmd}': {exc}",
            )

    @staticmethod
    def _looks_like_permission_error(returncode: int | None, stderr: str) -> bool:
        lower = stderr.lower()
        markers = (
            "permission denied",
            "operation not permitted",
            "must be root",
            "are you root",
            "can't read /dev/mem",
            "failed to read smbios",
        )
        return any(m in lower for m in markers) or (returncode == 1 and "dmidecode" in lower)


class SafeFileReader:
    """Read-only reader for allowlisted Linux procfs, sysfs, and os-release files."""

    def __init__(self, max_bytes: int = 262144) -> None:
        self.max_bytes = max_bytes

    def exists(self, path: str) -> bool:
        clean = validate_read_path(path)
        return Path(clean).exists()

    def read_text(self, path: str) -> tuple[str | None, str | None]:
        """Return (content, error_message) for an allowlisted path."""
        clean = validate_read_path(path)
        p = Path(clean)
        try:
            if not p.exists():
                return None, f"Path does not exist: {clean}"
            with p.open("r", encoding="utf-8", errors="replace") as handle:
                content = handle.read(self.max_bytes)
            return content, None
        except PermissionError:
            return None, f"Permission denied reading {clean}"
        except OSError as exc:
            return None, f"Error reading {clean}: {exc}"

    def list_dir(self, path: str) -> tuple[list[str], str | None]:
        """List entry names under an allowlisted sysfs directory."""
        clean = validate_read_path(path)
        p = Path(clean)
        try:
            if not p.exists() or not p.is_dir():
                return [], f"Directory does not exist: {clean}"
            return sorted(entry.name for entry in p.iterdir()), None
        except PermissionError:
            return [], f"Permission denied listing {clean}"
        except OSError as exc:
            return [], f"Error listing {clean}: {exc}"
