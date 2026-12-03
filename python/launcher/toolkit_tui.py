#!/usr/bin/env python3
"""Terminal launcher for the toolkit scripts: preview, run, and cancel them from one screen."""

import argparse
import sys
from pathlib import Path

# The launcher is a package (python/launcher), so the repository root must be importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from python.launcher.environment import detect
from python.launcher.registry import REPO_ROOT, load_scripts


def print_list() -> None:
    environment = detect()
    for message in environment.messages:
        label = "Warning" if message.level == "warning" else "Note"
        print(f"{label}: {message.text}\n")
    scripts = load_scripts(REPO_ROOT)
    for script in scripts:
        status = "ready" if script.available else "not available yet"
        print(f"{script.path:<44} {status}")
    ready = sum(1 for s in scripts if s.available)
    print(f"\n{ready} of {len(scripts)} scripts ready.")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Terminal launcher for the toolkit scripts. Pick a script, "
        "preview it with a dry run, run it, watch the output, cancel it.",
        epilog="Keys: r run or dry run, x run for real, c cancel, a/p/b filter "
        "all/Python/Bash, ctrl+l clear output, q quit.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="print which scripts are ready, and any warning about this system, then exit",
    )
    args = parser.parse_args(argv)

    if args.list:
        print_list()
        return 0

    try:
        from python.launcher.app import ToolkitApp
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.split(".")[0] in ("textual", "rich"):
            print(
                "Error: the 'textual' package is not installed. "
                "Run: pip install -r requirements.txt",
                file=sys.stderr,
            )
            return 1
        raise

    ToolkitApp().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
