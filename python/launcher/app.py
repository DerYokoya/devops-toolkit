"""The terminal UI: pick a script, preview it, run it, watch the output, cancel it."""

import time
from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Input,
    OptionList,
    RichLog,
    Static,
    TabbedContent,
    TabPane,
)
from textual.widgets.option_list import Option

from python.launcher.environment import Environment, detect
from python.launcher.registry import (
    REPO_ROOT,
    Script,
    build_command,
    display_command,
    load_scripts,
)
from python.launcher.runner import RunResult, ScriptRun

ORANGE = "#ff8a3d"
PYTHON_BLUE = "#5b9dff"
BASH_GREEN = "#6fcf6f"
DANGER = "#ff5f56"
DIM = "#a0a6b0"  # secondary text; readable on the dark background
CATEGORY = "#b9bfc9"  # category column; must stay readable on the highlighted row
UNAVAILABLE = "#7d838d"
WARN = "#ffcf5c"
LANG_COLOR = {"python": PYTHON_BLUE, "bash": BASH_GREEN}

SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

# A 5x5 pixel font drawn with half-block characters, so each letter keeps a
# distinct shape (D, P and S used to look alike) while the title stays 3 lines tall.
GLYPHS = {
    "D": ("####.", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "###..", "#....", "#####"),
    "V": ("#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "O": (".###.", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "####.", "#....", "#...."),
    "S": (".####", "#....", ".###.", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#.."),
    "L": ("#....", "#....", "#....", "#....", "#####"),
    "K": ("#...#", "#..#.", "###..", "#..#.", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "#####"),
    " ": (".....", ".....", ".....", ".....", "....."),
}
HALF_BLOCKS = {
    (False, False): " ",
    (True, False): "▀",
    (False, True): "▄",
    (True, True): "█",
}


def logo_lines(text: str = "DEVOPS TOOLKIT") -> tuple[str, str, str]:
    """Render the title as three equal-width lines (two pixel rows per text line)."""

    def line(row: int) -> str:
        top, bottom = 2 * row, 2 * row + 1
        letters = []
        for char in text:
            glyph = GLYPHS[char]
            letters.append(
                "".join(
                    HALF_BLOCKS[
                        (
                            glyph[top][col] == "#",
                            bottom < len(glyph) and glyph[bottom][col] == "#",
                        )
                    ]
                    for col in range(5)
                )
            )
        return " ".join(letters)

    return line(0), line(1), line(2)


class ConfirmScreen(ModalScreen[bool]):
    """Last question before a script changes something."""

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("escape", "answer(False)", "Cancel"),
        Binding("n", "answer(False)", "No"),
        Binding("y", "answer(True)", "Yes"),
    ]

    def __init__(self, command: str, script: Script):
        super().__init__()
        self.command = command
        self.script = script

    def compose(self) -> ComposeResult:
        risk = self.script.risk
        body = Text()
        body.append(f"Run {self.script.name} for real?\n\n", style="bold")
        body.append(f"$ {self.command}\n\n")
        if risk:
            body.append(f"{risk.label}: ", style=f"bold {DANGER}")
            body.append(risk.consequence)
        with Vertical(id="confirm"):
            yield Static(body)
            with Horizontal(id="confirm-buttons"):
                yield Button("Yes, run it", id="yes", variant="error")
                yield Button("No", id="no", variant="primary")

    def on_mount(self) -> None:
        self.query_one("#no", Button).focus()

    @on(Button.Pressed)
    def pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")

    def action_answer(self, answer: bool) -> None:
        self.dismiss(answer)


class ToolkitApp(App[None]):
    TITLE = "DevOps Toolkit"

    CSS = f"""
    Screen {{ background: #14161a; }}
    #logo {{ height: 4; padding: 0 1; color: {ORANGE}; background: #14161a; }}
    #banner {{ margin: 0 1; padding: 0 1; height: auto; }}
    #banner.warning {{ border: round {DANGER}; color: #ffd9d6; }}
    #banner.info {{ border: round {PYTHON_BLUE}; color: #cfe0ff; }}
    #main {{ height: 1fr; padding: 0 1; }}
    #scripts {{
        width: 52; border: heavy {ORANGE}; background: #181b20; padding: 0 1;
    }}
    #scripts:focus {{ border: heavy #ffb070; }}
    #scripts > .option-list--option-highlighted {{
        background: #2a303b; color: #ffffff; text-style: bold;
    }}
    #scripts:focus > .option-list--option-highlighted {{
        background: #3d4658; color: #ffffff; text-style: bold;
    }}
    #scripts > .option-list--option-hover {{ background: #232831; }}
    #right {{ width: 1fr; margin-left: 2; }}
    #detail {{
        height: auto; max-height: 16; border: tall #3a3f47; padding: 0 1;
    }}
    #args {{ margin-top: 1; border: tall #3a3f47; }}
    #args > .input--placeholder {{ color: #9aa1ac; text-style: italic; }}
    #args:focus {{ border: tall {ORANGE}; }}
    #detail, #args {{ border-title-color: #d5d9df; border-title-style: bold; }}
    #cmd {{ height: auto; padding: 0 1; color: #e6e8eb; }}
    #buttons {{ height: 3; margin-top: 1; }}
    #buttons Button {{ margin-right: 2; min-width: 18; }}
    #cancel {{ background: #3a3f47; color: #f0f2f5; }}
    #buttons Button:disabled {{ text-opacity: 60%; }}
    #status {{ height: 1; padding: 0 1; margin-top: 1; }}
    TabbedContent {{ height: 1fr; margin-top: 1; }}
    #output {{ background: #0e1013; border: tall #3a3f47; }}
    #history {{ height: 1fr; }}
    ConfirmScreen {{ align: center middle; }}
    #confirm {{
        width: 80; height: auto; padding: 1 2; background: #181b20;
        border: heavy {DANGER};
    }}
    #confirm-buttons {{ height: 3; margin-top: 1; }}
    #confirm-buttons Button {{ margin-right: 2; }}
    """

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("r", "run", "Run / dry run"),
        Binding("x", "run_real", "Run for real"),
        Binding("c", "cancel", "Cancel"),
        Binding("a", "filter('')", "All"),
        Binding("p", "filter('python')", "Python"),
        Binding("b", "filter('bash')", "Bash"),
        Binding("ctrl+l", "clear_output", "Clear output"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(
        self,
        repo_root: Path = REPO_ROOT,
        scripts: list[Script] | None = None,
        environment: Environment | None = None,
    ):
        super().__init__()
        self.repo_root = repo_root
        self.scripts = load_scripts(repo_root) if scripts is None else scripts
        self.env = environment if environment is not None else detect()
        self.lang_filter = ""
        self.current: Script | None = None
        self.runner: ScriptRun | None = None
        self._dry_ok: set[tuple[str, str]] = set()
        self._spinner_timer = None
        self._spinner_index = 0
        self._run_started = 0.0

    # ----- layout -----------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Static("\n".join(logo_lines()), id="logo")
        yield Static(id="banner")
        with Horizontal(id="main"):
            yield OptionList(id="scripts")
            with Vertical(id="right"):
                with VerticalScroll(id="detail"):
                    yield Static(id="info")
                yield Input(id="args")
                yield Static(id="cmd")
                with Horizontal(id="buttons"):
                    yield Button("Run", id="run", variant="success")
                    yield Button("Run for real", id="real", variant="error")
                    yield Button("Cancel", id="cancel")
                yield Static(id="status")
                with TabbedContent(initial="tab-output"):
                    with TabPane("Output", id="tab-output"):
                        yield RichLog(
                            id="output", markup=False, highlight=False, wrap=True
                        )
                    with TabPane("History", id="tab-history"):
                        yield DataTable(id="history", cursor_type="row")
        yield Footer()

    def on_mount(self) -> None:
        history = self.query_one("#history", DataTable)
        history.add_columns("Time", "Script", "Mode", "Result", "Seconds")
        self.query_one("#args", Input).border_title = "Arguments (optional)"
        self.query_one("#detail").border_title = "About this script"
        self._set_status("Pick a script on the left, then press r to run it.", DIM)
        self._show_environment()
        self._fill_list()
        self.query_one("#scripts", OptionList).focus()

    # ----- list and filters -------------------------------------------------

    def _visible(self) -> list[Script]:
        if not self.lang_filter:
            return self.scripts
        return [s for s in self.scripts if s.lang == self.lang_filter]

    def _option(self, script: Script) -> Option:
        text = Text()
        if script.available:
            text.append("● ", style=LANG_COLOR[script.lang])
            text.append(f"{script.name:<28}", style="bold")
            text.append(script.category, style=CATEGORY)
        else:
            text.append("○ ", style=UNAVAILABLE)
            text.append(f"{script.name:<28}", style=UNAVAILABLE)
            text.append("not available yet", style=f"italic {UNAVAILABLE}")
        return Option(text, id=script.path)

    def _fill_list(self) -> None:
        options = self.query_one("#scripts", OptionList)
        options.clear_options()
        visible = self._visible()
        options.add_options([self._option(s) for s in visible])
        ready = sum(1 for s in self.scripts if s.available)
        label = {"": "All", "python": "Python", "bash": "Bash"}[self.lang_filter]
        options.border_title = f"Scripts · {label}"
        options.border_subtitle = f"{ready} of {len(self.scripts)} ready"
        if visible:
            options.highlighted = 0
        else:
            self.current = None
            self._refresh_panel()

    def action_filter(self, lang: str) -> None:
        self.lang_filter = lang
        self._fill_list()

    @on(OptionList.OptionHighlighted, "#scripts")
    def _highlighted(self, event: OptionList.OptionHighlighted) -> None:
        self.current = next(
            (s for s in self.scripts if s.path == event.option_id), None
        )
        args = self.query_one("#args", Input)
        args.value = ""
        args.placeholder = self.current.extras.args_hint if self.current else ""
        self._refresh_panel()

    # ----- the environment banner -------------------------------------------

    def _show_environment(self) -> None:
        banner = self.query_one("#banner", Static)
        if not self.env.messages:
            banner.display = False
            return
        text = Text()
        for i, message in enumerate(self.env.messages):
            if i:
                text.append("\n")
            icon = "⚠  " if message.level == "warning" else "ℹ "
            text.append(icon, style="bold")
            text.append(message.text)
        has_warning = any(m.level == "warning" for m in self.env.messages)
        banner.set_classes("warning" if has_warning else "info")
        banner.update(text)

    # ----- detail panel -----------------------------------------------------

    def _args(self) -> str:
        return self.query_one("#args", Input).value.strip()

    def _commands(self) -> tuple[str, str] | None:
        """(dry-run command, real command) as typed in a terminal, or None if invalid."""
        script = self.current
        if script is None:
            return None
        try:
            dry = build_command(script, self._args(), real=False)
            real = build_command(script, self._args(), real=True)
        except ValueError:
            return None
        return display_command(script, dry), display_command(script, real)

    def _refresh_panel(self) -> None:
        script = self.current
        info = self.query_one("#info", Static)
        if script is None:
            info.update(Text("No script selected.", style=DIM))
            self._refresh_controls()
            return

        text = Text()
        text.append(script.name, style="bold")
        text.append("  ")
        text.append(script.lang.upper(), style=f"reverse {LANG_COLOR[script.lang]}")
        text.append("   ")
        text.append(f"  {script.category}\n", style=CATEGORY)
        text.append(script.description + "\n")
        text.append(f"{script.path}\n", style=DIM)
        extras = script.extras
        if not script.available:
            text.append(
                "\nNot available yet. The README lists this script, but "
                f"{script.path} is not in the repository.\n",
                style=f"bold {DANGER}",
            )
        else:
            if extras.args_hint:
                text.append("\nArguments  ", style="bold")
                text.append(extras.args_hint + "\n")
            if script.risk:
                text.append(f"\n⚠  {script.risk.label}. ", style=f"bold {DANGER}")
                text.append(script.risk.consequence + "\n")
            if extras.needs_root:
                text.append(
                    "\nA real run needs root (start the launcher with sudo).\n",
                    style="bold",
                )
            if extras.mac_note:
                on_mac = self.env.system == "macos"
                text.append(
                    f"\n{'⚠ ' if on_mac else ''}On macOS: {extras.mac_note}\n",
                    style=f"bold {WARN}" if on_mac else DIM,
                )
        info.update(text)
        self._refresh_controls()

    def _refresh_controls(self) -> None:
        script = self.current
        running = self.runner is not None
        commands = self._commands()
        run = self.query_one("#run", Button)
        real = self.query_one("#real", Button)
        cancel = self.query_one("#cancel", Button)
        args = self.query_one("#args", Input)
        cmd = self.query_one("#cmd", Static)

        usable = bool(script and script.available and commands and not running)
        args.disabled = not (script and script.available)
        run.label = "Dry run" if script and script.risk else "Run"
        run.disabled = not usable
        real.display = bool(script and script.risk)
        real.disabled = not (
            usable and script and (script.path, self._args()) in self._dry_ok
        )
        cancel.disabled = not running
        real.label = "Run for real (locked)" if real.disabled else "Run for real"

        text = Text()
        if script is None or not script.available:
            pass
        elif commands is None:
            text.append("The arguments have an unbalanced quote.", style=DANGER)
        elif script.risk:
            text.append("Dry run   ", style=f"bold {BASH_GREEN}")
            text.append(f"$ {commands[0]}\n")
            text.append("Real run  ", style=f"bold {DANGER}")
            text.append(f"$ {commands[1]}")
            if real.disabled:
                text.append(
                    "\nRun the dry run first; the real run unlocks after it succeeds.",
                    style=WARN,
                )
        else:
            text.append(f"$ {commands[0]}")
        cmd.update(text)

    @on(Input.Changed, "#args")
    def _args_changed(self) -> None:
        self._refresh_controls()

    @on(Input.Submitted, "#args")
    async def _args_submitted(self) -> None:
        await self.action_run()

    # ----- running ----------------------------------------------------------

    def _say(self, text: str, style: str = "") -> None:
        self.query_one("#output", RichLog).write(Text(text, style=style))

    def _blocked_reason(self, script: Script, real: bool) -> str | None:
        if self.env.system == "macos" and not script.extras.mac_supported:
            return f"{script.name} is not supported on macOS. {script.extras.mac_note}"
        if real and script.extras.needs_root and not self.env.is_root:
            command = self._commands()
            return (
                f"{script.name} needs root for a real run. Quit and start the launcher "
                "with sudo, or run it from a terminal:\n"
                f"  sudo {command[1] if command else script.path}"
            )
        return None

    async def action_run(self) -> None:
        await self._start(real=not (self.current and self.current.risk))

    async def action_run_real(self) -> None:
        script = self.current
        if script is None or not script.risk:
            return
        if (script.path, self._args()) not in self._dry_ok:
            self._set_status("Run the dry run first.", DANGER)
            return
        if self.runner is not None:
            return
        commands = self._commands()
        if commands is None:
            return

        async def after_confirm(confirmed: bool | None) -> None:
            if confirmed:
                await self._start(real=True)

        self.push_screen(ConfirmScreen(commands[1], script), after_confirm)

    async def _start(self, real: bool) -> None:
        script = self.current
        if script is None or not script.available or self.runner is not None:
            return
        reason = self._blocked_reason(script, real)
        if reason:
            self.query_one(TabbedContent).active = "tab-output"
            self._say(reason, DANGER)
            self._set_status("Not run.", DANGER)
            return
        try:
            argv = build_command(script, self._args(), real=real)
        except ValueError:
            return
        shown = display_command(script, argv)
        args = self._args()

        self.query_one(TabbedContent).active = "tab-output"
        log = self.query_one("#output", RichLog)
        if log.lines:
            log.write(Text(""))
        self._say(f"$ {shown}", f"bold {ORANGE}")

        self.runner = ScriptRun(
            argv, self.repo_root, lambda line: log.write(Text.from_ansi(line))
        )
        self._run_started = time.monotonic()
        self._spinner_timer = self.set_interval(0.1, self._tick)
        self._refresh_controls()
        self.run_worker(self._execute(script, args, real, shown), exclusive=False)

    async def _execute(self, script: Script, args: str, real: bool, shown: str) -> None:
        runner = self.runner
        assert runner is not None
        result = await runner.run()
        self.runner = None
        if self._spinner_timer is not None:
            self._spinner_timer.stop()
            self._spinner_timer = None
        self._finish(script, args, real, result)

    def _finish(self, script: Script, args: str, real: bool, result: RunResult) -> None:
        mode = "run" if not script.risk else ("real" if real else "dry run")
        seconds = f"{result.seconds:.1f}s"
        if result.error:
            summary, style, outcome = (
                f"Could not start: {result.error}",
                DANGER,
                "not started",
            )
            self._say(summary, DANGER)
        elif result.cancelled:
            summary, style, outcome = (
                f"■ Cancelled after {seconds}",
                WARN,
                "cancelled",
            )
            self._say("Cancelled.", WARN)
        elif result.ok:
            summary, style, outcome = (
                f"✔ Finished, exit code 0 · {seconds}",
                BASH_GREEN,
                "exit 0",
            )
            if script.risk and not real:
                self._dry_ok.add((script.path, args))
                summary += " · 'Run for real' is now available (x)"
        else:
            summary = f"✘ Finished with exit code {result.returncode} · {seconds}"
            style, outcome = DANGER, f"exit {result.returncode}"
        self._set_status(summary, style)
        self.query_one("#history", DataTable).add_row(
            time.strftime("%H:%M:%S"),
            script.name,
            mode,
            outcome,
            f"{result.seconds:.1f}",
        )
        self._refresh_controls()

    def _set_status(self, text: str, style: str = "") -> None:
        self.query_one("#status", Static).update(Text(text, style=style))

    def _tick(self) -> None:
        self._spinner_index = (self._spinner_index + 1) % len(SPINNER)
        elapsed = time.monotonic() - self._run_started
        self._set_status(
            f"{SPINNER[self._spinner_index]} Running… {elapsed:.0f}s", ORANGE
        )

    async def action_cancel(self) -> None:
        if self.runner is not None:
            self._set_status("Cancelling…", WARN)
            await self.runner.cancel()

    def action_clear_output(self) -> None:
        self.query_one("#output", RichLog).clear()

    async def action_quit(self) -> None:
        if self.runner is not None:
            await self.runner.cancel()
        self.exit()

    @on(Button.Pressed, "#run")
    async def _run_pressed(self) -> None:
        await self.action_run()

    @on(Button.Pressed, "#real")
    async def _real_pressed(self) -> None:
        await self.action_run_real()

    @on(Button.Pressed, "#cancel")
    async def _cancel_pressed(self) -> None:
        await self.action_cancel()
