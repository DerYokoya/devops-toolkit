"""What system the launcher runs on, and the warnings that follow from it."""

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Message:
    level: str  # "warning" or "info"
    text: str


@dataclass(frozen=True)
class Environment:
    system: str  # "linux", "macos", "windows" or "other"
    wsl: bool = False
    is_root: bool = False
    messages: list[Message] = field(default_factory=list)

    @property
    def supported(self) -> bool:
        """The README supports Linux, macOS, and Windows through WSL 2."""
        return self.system in ("linux", "macos")


def _in_wsl(env, proc_version: str) -> bool:
    return bool(env.get("WSL_DISTRO_NAME")) or "microsoft" in proc_version.lower()


def _read_proc_version() -> str:
    try:
        return Path("/proc/version").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def detect(
    platform: str | None = None,
    *,
    env=None,
    proc_version: str | None = None,
    cwd: str | None = None,
    is_root: bool | None = None,
) -> Environment:
    """Look at the system. Every input can be passed in, so tests need no mocks."""
    platform = sys.platform if platform is None else platform
    env = os.environ if env is None else env
    cwd = os.getcwd() if cwd is None else cwd
    if is_root is None:
        is_root = hasattr(os, "geteuid") and os.geteuid() == 0

    if platform in ("win32", "cygwin", "msys"):
        return Environment(
            "windows",
            is_root=is_root,
            messages=[
                Message(
                    "warning",
                    "Windows without WSL detected. These Bash and Python scripts are "
                    "written for Linux, macOS, or WSL 2 (Windows Subsystem for Linux) "
                    "and will not work in PowerShell or Command Prompt. Install WSL "
                    "with 'wsl --install' in PowerShell, then start this launcher from "
                    "your Linux home folder.",
                )
            ],
        )

    if platform == "darwin":
        return Environment(
            "macos",
            is_root=is_root,
            messages=[
                Message(
                    "info",
                    "macOS: the system Bash is 3.2 and find, date and touch are BSD "
                    "versions. Some scripts are untested or unsupported here; their "
                    "details show next to each script. 'brew install bash' gives a "
                    "newer Bash.",
                )
            ],
        )

    if platform.startswith("linux"):
        proc = _read_proc_version() if proc_version is None else proc_version
        wsl = _in_wsl(env, proc)
        messages = []
        if wsl and (cwd == "/mnt" or cwd.startswith("/mnt/")):
            messages.append(
                Message(
                    "warning",
                    "Running from a Windows drive (/mnt/...). Under WSL, permissions "
                    "and timestamps behave differently there. Work inside your Linux "
                    "home folder (~/) instead.",
                )
            )
        return Environment("linux", wsl=wsl, is_root=is_root, messages=messages)

    return Environment(
        "other",
        is_root=is_root,
        messages=[
            Message(
                "warning",
                f"Unrecognised system ({platform}). The toolkit is tested on Linux "
                "(including WSL 2) and, partly, on macOS. Other systems may not work.",
            )
        ],
    )
