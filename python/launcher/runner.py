"""Run one script as a subprocess, stream its output, and let it be cancelled."""

import asyncio
import os
import signal
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

GRACE_SECONDS = 3.0


@dataclass(frozen=True)
class RunResult:
    returncode: int | None  # None when the process could not be started
    cancelled: bool
    seconds: float
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.cancelled and self.error is None


class ScriptRun:
    """One execution. Create it, `await run()`, and call `cancel()` from elsewhere."""

    def __init__(
        self,
        argv: list[str],
        cwd: Path,
        on_line: Callable[[str], None],
        grace: float = GRACE_SECONDS,
    ):
        self.argv = argv
        self.cwd = cwd
        self.on_line = on_line
        self.grace = grace
        self.cancelled = False
        self._proc: asyncio.subprocess.Process | None = None

    async def run(self) -> RunResult:
        started = time.monotonic()
        env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        try:
            self._proc = await asyncio.create_subprocess_exec(
                *self.argv,
                cwd=self.cwd,
                env=env,
                stdin=asyncio.subprocess.DEVNULL,  # scripts must never wait for a keypress
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                # Own process group, so cancelling also stops the script's children.
                start_new_session=os.name == "posix",
                limit=2**20,
            )
        except FileNotFoundError:
            return RunResult(None, False, 0.0, f"'{self.argv[0]}' was not found")
        except OSError as exc:
            return RunResult(None, False, 0.0, str(exc))

        assert self._proc.stdout is not None
        while True:
            raw = await self._proc.stdout.readline()
            if not raw:
                break
            self.on_line(raw.decode("utf-8", errors="replace").rstrip("\r\n"))
        returncode = await self._proc.wait()
        return RunResult(returncode, self.cancelled, time.monotonic() - started)

    async def cancel(self) -> None:
        """Ask the script to stop (SIGTERM); force it (SIGKILL) after a grace period."""
        proc = self._proc
        if proc is None or proc.returncode is not None:
            return
        self.cancelled = True
        self._signal(signal.SIGTERM)
        exited = asyncio.ensure_future(proc.wait())
        done, _ = await asyncio.wait({exited}, timeout=self.grace)
        if not done:
            self._signal(getattr(signal, "SIGKILL", signal.SIGTERM))
            await exited

    def _signal(self, sig: int) -> None:
        proc = self._proc
        if proc is None or proc.returncode is not None:
            return
        try:
            if os.name == "posix":
                os.killpg(proc.pid, sig)
            else:
                proc.terminate()
        except (ProcessLookupError, PermissionError):
            pass
