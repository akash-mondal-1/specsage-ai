"""Strict command, argument, and file-path allowlist policies."""

import re
from pathlib import Path, PurePosixPath


class SecurityViolationError(PermissionError):
    """Raised when a command, argument, path, or tool call violates security policy."""


# Commands strictly permitted for read-only hardware inspection
ALLOWED_COMMANDS: dict[str, set[tuple[str, ...]]] = {
    "lscpu": {
        (),
        ("-J",),
        ("--json",),
    },
    "free": {
        ("-b",),
    },
    "lsblk": {
        ("-J", "-b", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM,MOUNTPOINTS"),
        ("-J", "-b", "-d", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM,MOUNTPOINTS"),
        ("-J", "-b", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM,MOUNTPOINT"),
        ("-b", "-d", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,RM"),
    },
    "lspci": {
        ("-nnk",),
        ("-vmm", "-nn"),
        ("-k",),
    },
    "dmidecode": {
        ("-t", "memory"),
        ("-t", "baseboard"),
        ("-t", "system"),
        ("-t", "bios"),
        ("-t", "chassis"),
    },
    "uname": {
        ("-a",),
        ("-r",),
        ("-m",),
    },
}

# Explicitly blocked escalation / shell / destructive binaries
PRIVILEGE_ESCALATION_COMMANDS: frozenset[str] = frozenset(
    {
        "sudo",
        "su",
        "pkexec",
        "doas",
        "gksudo",
        "kdesudo",
        "sh",
        "bash",
        "zsh",
        "dash",
        "fish",
        "cmd",
        "powershell",
        "pwsh",
        "python",
        "python3",
        "perl",
        "ruby",
        "awk",
        "sed",
        "rm",
        "mv",
        "cp",
        "dd",
        "mkfs",
        "fdisk",
        "parted",
        "chmod",
        "chown",
        "curl",
        "wget",
        "nc",
        "ssh",
    }
)

# Characters never permitted inside any argument token
SHELL_METACHAR_PATTERN = re.compile(r"[;&|`$><\n\r\x00(){}*?~\\]")

# Strictly read-only Linux procfs/sysfs/etc paths
ALLOWED_READ_EXACT_PATHS: frozenset[str] = frozenset(
    {
        "/proc/meminfo",
        "/proc/cpuinfo",
        "/proc/version",
        "/etc/os-release",
        "/usr/lib/os-release",
    }
)

ALLOWED_READ_PREFIXES: tuple[str, ...] = (
    "/sys/class/dmi/id/",
    "/sys/block/",
)

ALLOWED_READ_DIRS: frozenset[str] = frozenset(
    {
        "/sys/class/dmi/id",
        "/sys/block",
    }
)

SAFE_SYSFS_RELATIVE_PATTERN = re.compile(r"^[a-zA-Z0-9_.\-/]+$")


def validate_command_and_args(command: str, args: list[str] | tuple[str, ...]) -> tuple[str, list[str]]:
    """Validate an inspection command and its exact argument profile.

    Rejects:
    - Any path-qualified command name (must be bare basename in allowlist)
    - Any privilege escalation or shell binary
    - Any argument containing shell metacharacters
    - Any command or argument profile not explicitly allowlisted
    """
    if not command or not isinstance(command, str):
        raise SecurityViolationError("Command name must be a non-empty string.")

    clean_cmd = command.strip()
    if "/" in clean_cmd or "\\" in clean_cmd:
        raise SecurityViolationError(
            f"Path-qualified commands are not permitted: {clean_cmd!r}"
        )

    if clean_cmd in PRIVILEGE_ESCALATION_COMMANDS:
        raise SecurityViolationError(
            f"Blocked forbidden or privilege-escalation command: {clean_cmd!r}"
        )

    if clean_cmd not in ALLOWED_COMMANDS:
        raise SecurityViolationError(
            f"Command {clean_cmd!r} is not in the hardware inspection allowlist."
        )

    args_list = list(args)
    for arg in args_list:
        if not isinstance(arg, str):
            raise SecurityViolationError("All command arguments must be strings.")
        if SHELL_METACHAR_PATTERN.search(arg):
            raise SecurityViolationError(
                f"Shell metacharacter detected in argument {arg!r} for {clean_cmd!r}."
            )

    args_tuple = tuple(args_list)
    allowed_profiles = ALLOWED_COMMANDS[clean_cmd]
    if args_tuple not in allowed_profiles:
        raise SecurityViolationError(
            f"Arguments {args_list!r} are not allowlisted for command {clean_cmd!r}."
        )

    return clean_cmd, args_list


def validate_read_path(path: str) -> str:
    """Validate that a filesystem path is an allowlisted read-only Linux system path."""
    if not path or not isinstance(path, str):
        raise SecurityViolationError("File path must be a non-empty string.")

    if "\x00" in path or ".." in Path(path).parts or ".." in PurePosixPath(path).parts:
        raise SecurityViolationError(f"Path traversal or null byte rejected: {path!r}")

    normalized = path.replace("\\", "/")
    if normalized in ALLOWED_READ_EXACT_PATHS or normalized.rstrip("/") in ALLOWED_READ_DIRS:
        return normalized

    for prefix in ALLOWED_READ_PREFIXES:
        if normalized.startswith(prefix):
            remainder = normalized[len(prefix) :]
            if remainder and SAFE_SYSFS_RELATIVE_PATTERN.match(remainder):
                return normalized

    raise SecurityViolationError(
        f"Path {path!r} is outside the read-only system inspection allowlist."
    )
