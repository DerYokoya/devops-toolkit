import asyncio
import os
import time

import pytest

pytest.importorskip("textual")

from python.launcher.app import ToolkitApp, logo_lines
from python.launcher.environment import Environment, detect
from python.launcher.registry import (
    EXTRAS,
    REPO_ROOT,
    Extras,
    Risk,
    Script,
    build_command,
    display_command,
    load_scripts,
)
from python.launcher.runner import ScriptRun

# ---------- registry ----------


def test_registry_lists_every_script_the_readme_announces():
    scripts = load_scripts(REPO_ROOT)
    assert len(scripts) == 20
    assert len({s.path for s in scripts}) == 20
    assert all(s.description for s in scripts)


def test_availability_follows_the_real_files():
    for script in load_scripts(REPO_ROOT):
        assert script.available == (REPO_ROOT / script.path).is_file(), script.path


def test_extras_only_describe_scripts_the_readme_lists():
    announced = {s.path for s in load_scripts(REPO_ROOT)}
    assert set(EXTRAS) <= announced


def test_a_script_missing_from_the_repo_is_not_available(tmp_path):
    (tmp_path / "README.md").write_text(
        "### Bash\n\n| Script | What it does |\n|---|---|\n"
        "| `backup/backup.sh` | Back up a folder |\n"
        "| `backup/gone.sh` | Not written yet |\n"
        "\n## Next\n",
        encoding="utf-8",
    )
    (tmp_path / "bash" / "backup").mkdir(parents=True)
    (tmp_path / "bash" / "backup" / "backup.sh").write_text("#!/bin/bash\n")
    found = {s.name: s.available for s in load_scripts(tmp_path)}
    assert found == {"backup.sh": True, "gone.sh": False}


def test_without_a_readme_there_are_no_scripts(tmp_path):
    assert load_scripts(tmp_path) == []


def script_for(path):
    return next(s for s in load_scripts(REPO_ROOT) if s.path == path)


def test_default_dry_scripts_get_their_flag_only_for_a_real_run():
    backup = script_for("bash/backup/backup.sh")
    assert build_command(backup, "", real=False) == ["bash", "bash/backup/backup.sh"]
    assert build_command(backup, "", real=True) == [
        "bash",
        "bash/backup/backup.sh",
        "--apply",
    ]


def test_dry_run_flag_scripts_get_their_flag_only_for_a_preview():
    deploy = script_for("bash/deployment/deploy.sh")
    assert build_command(deploy, "--app web", real=False)[2:] == [
        "--dry-run",
        "--app",
        "web",
    ]
    assert build_command(deploy, "--app web", real=True)[2:] == ["--app", "web"]


def test_stale_branch_cleaner_real_run_skips_its_own_prompt():
    stale = script_for("bash/git/stale-branch-cleaner.sh")
    assert build_command(stale, "", real=True)[2:] == ["--delete", "--yes"]
    assert build_command(stale, "", real=False)[2:] == []


def test_python_scripts_run_with_the_current_interpreter():
    argv = build_command(
        script_for("python/files/duplicate_finder.py"), "photos", real=True
    )
    assert argv[1:] == ["python/files/duplicate_finder.py", "photos"]


def test_arguments_are_split_like_a_shell_would():
    deploy = script_for("bash/deployment/deploy.sh")
    argv = build_command(deploy, '--app "my app"', real=True)
    assert argv[-2:] == ["--app", "my app"]
    with pytest.raises(ValueError):
        build_command(deploy, '--app "oops', real=True)


def test_display_command_reads_like_a_terminal_command():
    backup = script_for("bash/backup/backup.sh")
    assert (
        display_command(backup, build_command(backup, "", real=True))
        == "./bash/backup/backup.sh --apply"
    )
    health = script_for("python/monitoring/health_check.py")
    shown = display_command(health, build_command(health, "https://a.test", real=True))
    assert shown == "python3 python/monitoring/health_check.py https://a.test"


# ---------- environment ----------


def test_windows_without_wsl_gets_a_warning_that_names_wsl():
    env = detect("win32", env={}, is_root=False)
    assert env.system == "windows" and not env.supported
    assert env.messages[0].level == "warning"
    assert "WSL" in env.messages[0].text and "wsl --install" in env.messages[0].text


def test_plain_linux_has_no_messages():
    env = detect(
        "linux",
        env={},
        proc_version="Linux version 6.8 (gcc)",
        cwd="/home/a",
        is_root=False,
    )
    assert env.system == "linux" and env.supported and not env.wsl
    assert env.messages == []


def test_wsl_is_recognised_and_is_supported():
    by_variable = detect(
        "linux", env={"WSL_DISTRO_NAME": "Ubuntu"}, proc_version="", cwd="/home/a"
    )
    by_kernel = detect(
        "linux", env={}, proc_version="Linux ... microsoft-standard-WSL2", cwd="/home/a"
    )
    assert by_variable.wsl and by_variable.supported
    assert by_kernel.wsl and by_kernel.supported


def test_wsl_warns_when_started_from_a_windows_drive():
    env = detect(
        "linux",
        env={"WSL_DISTRO_NAME": "Ubuntu"},
        proc_version="",
        cwd="/mnt/c/Users/a",
    )
    assert [m.level for m in env.messages] == ["warning"]
    assert "/mnt" in env.messages[0].text


def test_a_mnt_folder_is_fine_outside_wsl():
    env = detect("linux", env={}, proc_version="Linux version 6.8", cwd="/mnt/data")
    assert env.messages == []


def test_macos_gets_an_info_note_not_a_warning():
    env = detect("darwin", env={}, is_root=False)
    assert env.system == "macos" and env.supported
    assert [m.level for m in env.messages] == ["info"]


def test_unknown_systems_get_a_warning():
    env = detect("freebsd14", env={}, is_root=False)
    assert env.system == "other" and not env.supported
    assert env.messages[0].level == "warning"


# ---------- runner ----------


def run(argv, cwd, grace=3.0):
    lines = []
    runner = ScriptRun(argv, cwd, lines.append, grace=grace)
    result = asyncio.run(runner.run())
    return result, lines


def test_runner_streams_output_and_reports_the_exit_code(tmp_path):
    result, lines = run(["bash", "-c", "echo one; echo two >&2; exit 0"], tmp_path)
    assert result.ok and result.returncode == 0
    assert sorted(lines) == ["one", "two"]  # stderr is merged in


def test_runner_reports_a_failing_exit_code(tmp_path):
    result, _ = run(["bash", "-c", "exit 3"], tmp_path)
    assert result.returncode == 3 and not result.ok


def test_runner_reports_a_missing_command(tmp_path):
    result, _ = run(["definitely-not-a-command-xyz"], tmp_path)
    assert result.returncode is None and "not found" in result.error


def test_scripts_cannot_wait_for_input(tmp_path):
    result, lines = run(["bash", "-c", "read x || echo no-input"], tmp_path)
    assert result.ok and lines == ["no-input"]


def test_runner_runs_in_the_given_folder(tmp_path):
    _, lines = run(["bash", "-c", "pwd"], tmp_path)
    assert lines == [str(tmp_path.resolve())]


def test_cancel_stops_the_script_and_its_children(tmp_path):
    async def scenario():
        lines = []
        runner = ScriptRun(
            ["bash", "-c", "sleep 30 & echo started; wait"], tmp_path, lines.append
        )
        task = asyncio.create_task(runner.run())
        while not lines:
            await asyncio.sleep(0.05)
        began = time.monotonic()
        await runner.cancel()
        result = await task
        return result, time.monotonic() - began

    result, seconds = asyncio.run(scenario())
    assert result.cancelled and not result.ok
    assert seconds < 3


def test_cancel_escalates_to_kill_when_a_script_ignores_sigterm(tmp_path):
    async def scenario():
        lines = []
        runner = ScriptRun(
            ["bash", "-c", "trap '' TERM; echo ready; while true; do sleep 0.1; done"],
            tmp_path,
            lines.append,
            grace=0.5,
        )
        task = asyncio.create_task(runner.run())
        while not lines:
            await asyncio.sleep(0.05)
        await runner.cancel()
        return await asyncio.wait_for(task, 5)

    assert asyncio.run(scenario()).cancelled


# ---------- the UI ----------


def make_repo(tmp_path):
    """A tiny repository with demo scripts, so UI tests never touch real scripts."""
    folder = tmp_path / "bash" / "demo"
    folder.mkdir(parents=True)
    (folder / "hello.sh").write_text("echo hello from demo\n")
    (folder / "slow.sh").write_text("echo started\nsleep 30\n")
    (folder / "danger.sh").write_text(
        'if [ "$1" = "--apply" ]; then echo APPLIED; else echo PREVIEW ONLY; fi\n'
    )
    (folder / "rootonly.sh").write_text(
        'if [ "$1" = "--apply" ]; then echo ran as root; else echo preview; fi\n'
    )
    (folder / "linuxonly.sh").write_text("echo linux\n")

    def script(name, description, available=True, extras=None):
        extras = extras or Extras()
        return Script(f"bash/demo/{name}", description, extras, available)

    risk = Risk("Changes things", "Applies the change for real.")
    return [
        script("hello.sh", "Says hello."),
        script("slow.sh", "Takes a long time."),
        script(
            "danger.sh",
            "Changes things.",
            extras=Extras(apply_flags=("--apply",), risk=risk),
        ),
        script(
            "rootonly.sh",
            "Needs root.",
            extras=Extras(needs_root=True, apply_flags=("--apply",), risk=risk),
        ),
        script(
            "linuxonly.sh",
            "Linux only.",
            extras=Extras(mac_supported=False, mac_note="Needs Linux."),
        ),
        script("missing.sh", "Not written yet.", available=False),
        Script("python/demo/py.py", "A Python one.", Extras(), False),
    ]


def make_app(tmp_path, system="linux", is_root=False, messages=None):
    scripts = make_repo(tmp_path)
    env = Environment(system, is_root=is_root, messages=messages or [])
    return ToolkitApp(repo_root=tmp_path, scripts=scripts, environment=env)


async def select(app, pilot, name):
    options = app.query_one("#scripts")
    index = next(i for i, s in enumerate(app._visible()) if s.name == name)
    options.highlighted = index
    await pilot.pause()


async def wait_idle(app, pilot, seconds=10):
    deadline = time.monotonic() + seconds
    await pilot.pause()
    while app.runner is not None and time.monotonic() < deadline:
        await pilot.pause(0.05)
    await pilot.pause()
    assert app.runner is None, "the run did not finish"


def output_text(app):
    return "\n".join(strip.text for strip in app.query_one("#output").lines)


def status_text(app):
    return str(app.query_one("#status").render())


def test_title_logo_is_three_lines_of_equal_width():
    lines = logo_lines()
    assert len(lines) == 3
    assert len({len(line) for line in lines}) == 1
    assert all(line.strip() for line in lines)


def test_every_logo_letter_has_its_own_shape():
    from python.launcher.app import GLYPHS

    assert len(set(GLYPHS.values())) == len(GLYPHS)
    assert {len(row) for glyph in GLYPHS.values() for row in glyph} == {5}


def test_language_badge_does_not_highlight_its_spacing(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            await select(app, pilot, "hello.sh")
            rendered = app.query_one("#info").render()
            badge_start = rendered.plain.index("BASH")
            assert rendered.get_style_at_offset(badge_start).reverse
            assert not rendered.get_style_at_offset(badge_start - 1).reverse
            assert not rendered.get_style_at_offset(badge_start + len("BASH")).reverse

    asyncio.run(scenario())


def test_risk_warning_has_clear_spacing_after_icon(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            await select(app, pilot, "danger.sh")
            rendered = app.query_one("#info").render()
            assert "⚠  Changes things." in rendered.plain

    asyncio.run(scenario())


def test_every_script_is_listed_and_the_missing_ones_say_so(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            options = app.query_one("#scripts")
            assert options.option_count == 7
            assert "ready" in options.border_subtitle
            await select(app, pilot, "missing.sh")
            assert app.query_one("#run").disabled
            assert "Not available yet" in str(app.query_one("#info").render())
            assert "not available yet" in str(options.get_option_at_index(5).prompt)

    asyncio.run(scenario())


def test_filter_keys_narrow_the_list(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            options = app.query_one("#scripts")
            await pilot.press("p")
            assert options.option_count == 1
            await pilot.press("b")
            assert options.option_count == 6
            await pilot.press("a")
            assert options.option_count == 7

    asyncio.run(scenario())


def test_windows_users_see_a_warning_banner(tmp_path):
    async def scenario():
        env = detect("win32", env={}, is_root=False)
        app = ToolkitApp(
            repo_root=tmp_path, scripts=make_repo(tmp_path), environment=env
        )
        async with app.run_test():
            banner = app.query_one("#banner")
            assert banner.display and banner.has_class("warning")
            assert "WSL" in str(banner.render())

    asyncio.run(scenario())


def test_linux_users_see_no_banner(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test():
            assert not app.query_one("#banner").display

    asyncio.run(scenario())


def test_running_a_script_shows_its_output_and_records_history(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            await select(app, pilot, "hello.sh")
            await pilot.press("r")
            await wait_idle(app, pilot)
            assert "$ ./bash/demo/hello.sh" in output_text(app)
            assert "hello from demo" in output_text(app)
            assert "exit code 0" in status_text(app)
            history = app.query_one("#history")
            assert history.row_count == 1

    asyncio.run(scenario())


def test_the_real_run_unlocks_only_after_a_successful_dry_run_and_asks_first(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            await select(app, pilot, "danger.sh")
            assert str(app.query_one("#run").label) == "Dry run"
            assert app.query_one("#real").disabled
            assert "locked" in str(app.query_one("#real").label)

            await pilot.press("x")  # not allowed yet
            await pilot.pause()
            assert app.runner is None and "APPLIED" not in output_text(app)

            await pilot.press("r")
            await wait_idle(app, pilot)
            assert "PREVIEW ONLY" in output_text(app)
            assert not app.query_one("#real").disabled
            assert str(app.query_one("#real").label) == "Run for real"

            await pilot.press("x")
            await pilot.pause()
            await pilot.press("n")  # decline the confirmation
            await pilot.pause()
            assert "APPLIED" not in output_text(app)

            await pilot.press("x")
            await pilot.pause()
            await pilot.press("y")
            await wait_idle(app, pilot)
            assert "APPLIED" in output_text(app)
            assert app.query_one("#history").row_count == 2

    asyncio.run(scenario())


def test_changing_the_arguments_locks_the_real_run_again(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            await select(app, pilot, "danger.sh")
            await pilot.press("r")
            await wait_idle(app, pilot)
            assert not app.query_one("#real").disabled
            app.query_one("#args").value = "other-folder"
            await pilot.pause()
            assert app.query_one("#real").disabled

    asyncio.run(scenario())


def test_a_running_script_can_be_cancelled(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            await select(app, pilot, "slow.sh")
            await pilot.press("r")
            for _ in range(100):
                if "started" in output_text(app):
                    break
                await pilot.pause(0.05)
            assert app.runner is not None
            assert not app.query_one("#cancel").disabled
            assert app.query_one("#run").disabled  # one run at a time
            await pilot.press("c")
            await wait_idle(app, pilot)
            assert "Cancelled" in status_text(app)
            assert app.query_one("#history").row_count == 1

    asyncio.run(scenario())


def test_scripts_unsupported_on_macos_are_not_run_there(tmp_path):
    async def scenario():
        app = make_app(tmp_path, system="macos")
        async with app.run_test() as pilot:
            await select(app, pilot, "linuxonly.sh")
            await pilot.press("r")
            await pilot.pause()
            assert "not supported on macOS" in output_text(app)
            assert "ran" not in output_text(app) and "linux\n" not in output_text(app)

    asyncio.run(scenario())


def test_the_same_script_runs_on_linux(tmp_path):
    async def scenario():
        app = make_app(tmp_path, system="linux")
        async with app.run_test() as pilot:
            await select(app, pilot, "linuxonly.sh")
            await pilot.press("r")
            await wait_idle(app, pilot)
            assert "linux" in output_text(app)

    asyncio.run(scenario())


def test_a_real_run_that_needs_root_is_refused_without_root(tmp_path):
    async def scenario():
        app = make_app(tmp_path, is_root=False)
        async with app.run_test() as pilot:
            await select(app, pilot, "rootonly.sh")
            await pilot.press("r")
            await wait_idle(app, pilot)
            await pilot.press("x")
            await pilot.pause()
            await pilot.press("y")
            await pilot.pause()
            assert "needs root" in output_text(app)
            assert "sudo" in output_text(app)
            assert "ran as root" not in output_text(app)

    asyncio.run(scenario())


@pytest.mark.skipif(os.name != "posix", reason="process groups")
def test_quitting_while_a_script_runs_stops_it(tmp_path):
    async def scenario():
        app = make_app(tmp_path)
        async with app.run_test() as pilot:
            await select(app, pilot, "slow.sh")
            await pilot.press("r")
            for _ in range(100):
                if "started" in output_text(app):
                    break
                await pilot.pause(0.05)
            runner = app.runner
            await pilot.press("q")
            await pilot.pause()
            assert runner.cancelled

    asyncio.run(scenario())
