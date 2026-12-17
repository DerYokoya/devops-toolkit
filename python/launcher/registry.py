"""The scripts of this repository, as the launcher knows them.

The README script tables decide WHICH scripts exist and what they do. The table
below only adds what the README does not say: the argument hint, how a script
is previewed (dry run) and applied, and its risks. A script is "available" when
its file is really in the repository.
"""

import re
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

CATEGORY_NAMES = {
    "backup": "Backup",
    "monitoring": "Monitoring",
    "deployment": "Deployment",
    "git": "Git",
    "admin": "Admin",
    "reporting": "Reporting",
    "data": "Data",
    "files": "Files",
    "scaffolding": "Scaffolding",
}


@dataclass(frozen=True)
class Risk:
    label: str
    consequence: str


@dataclass(frozen=True)
class Extras:
    """What the launcher knows about a script beyond its README line."""

    args_hint: str = ""
    # Flags added for a dry run, for scripts that change things when run plainly.
    dry_flags: tuple[str, ...] = ()
    # Flags added for a real run, for scripts that are a dry run by default.
    apply_flags: tuple[str, ...] = ()
    risk: Risk | None = None
    needs_root: bool = False  # for a real run
    mac_note: str = ""
    mac_supported: bool = True


EXTRAS = {
    "bash/monitoring/cron-audit.sh": Extras(
        args_hint="[--log-file FILE] [--since-hours HOURS]",
        mac_note="Uses GNU date and Linux cron logs; only supported on Linux or WSL.",
        mac_supported=False,
    ),
    "bash/admin/package-update-check.sh": Extras(
        mac_note="Requires a supported Linux package manager (apt, dnf, yum, or apk).",
        mac_supported=False,
    ),
    "bash/backup/backup.sh": Extras(
        args_hint="[TARGET BACKUP [N]]",
        apply_flags=("--apply",),
        risk=Risk(
            "Deletes old backups",
            "Creates a verified archive, then permanently deletes the oldest "
            "backup-*.tar.gz files so only the newest N remain. The folder being "
            "backed up is never modified.",
        ),
        mac_note="Written for Bash 3.2 and BSD find, but untested on macOS.",
    ),
    "bash/backup/log-rotate.sh": Extras(
        args_hint="[AGE_YOUNG AGE_OLD]",
        apply_flags=("--apply",),
        risk=Risk(
            "Destructive",
            "Compresses *.log files between the two ages into an archive and "
            "removes the originals, then permanently deletes logs older than "
            "AGE_OLD days.",
        ),
        mac_note="Written for Bash 3.2 and BSD find, but untested on macOS.",
    ),
    "bash/monitoring/disk-memory-monitor.sh": Extras(
        args_hint="[STORAGE_LIMIT RAM_LIMIT]",
        mac_note="Not supported on macOS: it needs the free command, which only exists on Linux.",
        mac_supported=False,
    ),
    "bash/monitoring/failed-login-detector.sh": Extras(
        args_hint="[LOGFILE [TOP_N]]",
    ),
    "bash/deployment/deploy.sh": Extras(
        args_hint="--app NAME [--branch NAME] [--health-url URL]",
        dry_flags=("--dry-run",),
        risk=Risk(
            "Deploys code",
            "Pulls the latest code, runs npm ci and db-migrate up, and reloads "
            "the pm2 app. If a step fails, nothing is rolled back automatically.",
        ),
    ),
    "bash/deployment/env-check.sh": Extras(
        mac_note=(
            "Needs Bash 4+ because it uses declare -A. macOS ships Bash 3.2; "
            "install a newer one with: brew install bash"
        ),
    ),
    "bash/git/stale-branch-cleaner.sh": Extras(
        args_hint="[--months N] [--local-only|--remote-only]",
        # --yes: the launcher's own confirmation replaces the script's y/N prompt,
        # which could not be answered from here.
        apply_flags=("--delete", "--yes"),
        risk=Risk(
            "Deletes branches",
            "Deletes the listed merged and stale branches, local and remote. "
            "Remote deletions cannot be undone by this script.",
        ),
        mac_note="Needs GNU date, so it only runs on Linux or WSL.",
        mac_supported=False,
    ),
    "bash/git/pre-commit-check.sh": Extras(args_hint="[--all]"),
    "bash/admin/provision-users.sh": Extras(
        args_hint="[--group NAME] users.txt",
        dry_flags=("--dry-run",),
        needs_root=True,
        risk=Risk(
            "Creates users",
            "Creates the listed user accounts and adds their SSH public keys. "
            "No passwords are set and no sudo rights are granted. Needs root.",
        ),
        mac_note="Creates accounts with useradd, which macOS does not provide.",
        mac_supported=False,
    ),
    "python/monitoring/health_check.py": Extras(
        args_hint="URL [URL ...]  or  --file urls.txt [--timeout 5]"
    ),
    "python/monitoring/metrics_export.py": Extras(
        args_hint="URL [URL ...] -o FILE.prom  or  --push URL [--job NAME] [--label K=V]"
    ),
    "python/backup/pg_backup_restore.py": Extras(
        args_hint="backup --dbname NAME --output-dir DIR  or  restore ARCHIVE --dbname NAME",
        dry_flags=("--dry-run",),
        risk=Risk(
            "Restores a database",
            "Writes the selected archive into the target database. With --clean, "
            "matching existing objects are dropped first; that mode requires --yes.",
        ),
    ),
    "python/monitoring/ssl_expiry_check.py": Extras(
        args_hint="https://URL [...]  or  --file urls.txt [--warn-days 30]"
    ),
    "python/reporting/log_analyzer.py": Extras(
        args_hint="FILE [FILE ...] [--date YYYY-MM-DD] [--top N]"
    ),
    "python/reporting/api_report.py": Extras(
        args_hint="ENDPOINT -o OUTPUT [--records-key KEY] [--max-pages N]"
    ),
    "python/data/csv_cleaner.py": Extras(
        args_hint="input.csv [-o OUTPUT] [--date-column NAME]"
    ),
    "python/files/duplicate_finder.py": Extras(args_hint="DIRECTORY"),
    "python/files/organize_files.py": Extras(
        args_hint="DIRECTORY [--by extension|date]",
        apply_flags=("--apply",),
        risk=Risk(
            "Moves files",
            "Moves the files directly inside the folder into subfolders. "
            "Existing files are never overwritten.",
        ),
    ),
    "python/scaffolding/bootstrap_project.py": Extras(
        args_hint="DIRECTORY [--name NAME] [--author AUTHOR] [--no-git]",
        dry_flags=("--dry-run",),
        risk=Risk(
            "Creates files",
            "Creates the standard folders and files in the project folder and "
            "runs git init. Existing files are never overwritten.",
        ),
    ),
}

README_ROW = re.compile(r"^\| `([a-z_\-]+/[a-z_\-]+\.(?:sh|py))` \| (.+) \|\s*$")


@dataclass(frozen=True)
class Script:
    path: str  # relative to the repository root, e.g. "bash/backup/backup.sh"
    description: str
    extras: Extras
    available: bool

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[1]

    @property
    def lang(self) -> str:
        return "python" if self.path.startswith("python/") else "bash"

    @property
    def category(self) -> str:
        folder = self.path.split("/")[1]
        return CATEGORY_NAMES.get(folder, folder.capitalize())

    @property
    def risk(self) -> Risk | None:
        return self.extras.risk


def load_scripts(repo_root: Path = REPO_ROOT) -> list[Script]:
    """Every script the README announces, in README order, with real availability."""
    readme = repo_root / "README.md"
    announced: list[tuple[str, str]] = []
    if readme.is_file():
        section = None
        for line in readme.read_text(encoding="utf-8").splitlines():
            if line.startswith("### Bash"):
                section = "bash"
            elif line.startswith("### Python"):
                section = "python"
            elif line.startswith("## "):
                section = None
            match = README_ROW.match(line)
            if match and section:
                announced.append((f"{section}/{match.group(1)}", match.group(2)))
    return [
        Script(
            path=path,
            description=description,
            extras=EXTRAS.get(path, Extras()),
            available=(repo_root / path).is_file(),
        )
        for path, description in announced
    ]


def build_command(
    script: Script, args: str, *, real: bool, python: str = sys.executable
) -> list[str]:
    """The argument list to execute. `real` False means preview (dry run).

    Raises ValueError when the arguments have an unbalanced quote.
    """
    extras = script.extras
    flags = list(extras.apply_flags) if real else list(extras.dry_flags)
    interpreter = python if script.lang == "python" else "bash"
    return [interpreter, script.path, *flags, *shlex.split(args)]


def display_command(script: Script, argv: list[str]) -> str:
    """The command as a user would type it in a terminal from the repository root."""
    rest = shlex.join(argv[2:])
    prefix = "python3 " + script.path if script.lang == "python" else "./" + script.path
    return f"{prefix} {rest}".strip()
