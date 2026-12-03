![Status](https://img.shields.io/badge/status-in%20development-orange)

# devops-toolkit

A collection of small Bash and Python scripts that automate repetitive system, deployment, and monitoring tasks. Bash handles quick command-line glue work, and Python handles anything that needs parsing, APIs, or real error handling.

![Shell Check](https://github.com/DerYokoya/devops-toolkit/actions/workflows/shellcheck.yml/badge.svg?branch=main)
![Python Check](https://github.com/DerYokoya/devops-toolkit/actions/workflows/python.yml/badge.svg?branch=main)

## Why this exists

Manual, repetitive tasks are slow and error-prone. Each script here replaces one of them with something repeatable, logged, and safe to run on a schedule.

## Repository structure

```
devops-toolkit/
├── README.md
├── LICENSE
├── .gitignore
├── .gitattributes
├── requirements.txt
├── .github/
│   └── workflows/
│       ├── shellcheck.yml                # ShellCheck every push
│       └── python.yml                    # Ruff lint/format + pytest on every push
├── bash/
│   ├── backup/
│   │   ├── backup.sh
│   │   └── log-rotate.sh
│   ├── monitoring/
│   │   ├── disk-memory-monitor.sh
│   │   ├── failed-login-detector.sh
│   │   └── cron-audit.sh
│   ├── deployment/
│   │   ├── deploy.sh
│   │   └── env-check.sh
│   ├── git/
│   │   ├── stale-branch-cleaner.sh
│   │   └── pre-commit-check.sh
│   └── admin/
│       ├── package-update-check.sh
│       └── provision-users.sh
├── python/
│   ├── backup/
│   │   └── pg_backup_restore.py
│   ├── monitoring/
│   │   ├── health_check.py
│   │   └── ssl_expiry_check.py
│   ├── reporting/
│   │   ├── log_analyzer.py
│   │   └── api_report.py
│   ├── data/
│   │   └── csv_cleaner.py
│   ├── files/
│   │   ├── duplicate_finder.py
│   │   └── organize_files.py
│   ├── scaffolding/
│   │   └── bootstrap_project.py
│   └── launcher/                   # Terminal UI for the scripts above
│       └── toolkit_tui.py
├── tests/
│   ├── bash/
│   └── python/
└── docs/
    ├── cron-examples.md
    └── examples/                   # Sample output and cron entries
```

## Screenshots and demo

Screenshots are not included yet. When preparing this project for a portfolio,
save real captures under `docs/screenshots/` using these placeholder filenames,
then replace the filenames below with the final image names:

| Placeholder | Capture |
|---|---|
| `docs/screenshots/placeholder_1.png` | Launcher list showing all scripts ready, with the terminal text readable. |
| `docs/screenshots/placeholder_2.png` | Cron audit report with recent, stale, and explicitly failed jobs from sample data. |
| `docs/screenshots/placeholder_3.png` | Package update summary showing normal and security updates. |
| `docs/screenshots/placeholder_4.png` | API report export completing, plus a small sanitized CSV preview. |
| `docs/screenshots/placeholder_5.png` | PostgreSQL backup and restore dry run; use a test database and redact connection details. |
| `docs/screenshots/placeholder_6.png` | CI or local test results showing pytest, Ruff, and ShellCheck passing. |

Use synthetic or public sample data. Never show API tokens, passwords, private
hostnames, database contents, or other sensitive information. Crop captures to
the relevant terminal or UI, keep font size readable, and use consistent
dimensions.

A video is optional, but a polished 30–60 second walkthrough can help recruiters
see the tools in action. Show the launcher, run one safe example such as the log
analyzer, and briefly show its output and test checks. Keep it focused, use
sanitized sample data, and link to the hosted video or save it as
`docs/screenshots/placeholder_demo.mp4` until you choose a final filename.

## Scripts

### Bash

| Script | What it does |
|---|---|
| `backup/backup.sh` | Copies a project folder to a timestamped archive and keeps only the last N backups. |
| `backup/log-rotate.sh` | Compresses and archives logs older than a set number of days and deletes the oldest ones. |
| `monitoring/disk-memory-monitor.sh` | Checks disk and memory usage and alerts when a threshold is passed. |
| `monitoring/failed-login-detector.sh` | Scans auth logs for repeated failed SSH attempts and lists the offending IPs. |
| `monitoring/cron-audit.sh` | Lists scheduled jobs on a machine and flags any that failed or have not run recently. |
| `deployment/deploy.sh` | Pulls the latest code, installs dependencies, runs migrations, and restarts the service. |
| `deployment/env-check.sh` | Verifies required tools, versions, and environment variables before a project runs. |
| `git/stale-branch-cleaner.sh` | Finds and deletes Git branches that are merged or untouched for months. |
| `git/pre-commit-check.sh` | Runs the linter and tests before each commit and blocks it if anything fails. |
| `admin/package-update-check.sh` | Lists outdated system packages and marks security updates where the package manager exposes that information. |
| `admin/provision-users.sh` | Creates users, sets permissions, and adds SSH keys from a single list. |

### Python

| Script | What it does |
|---|---|
| `backup/pg_backup_restore.py` | Creates compressed PostgreSQL dumps and restores them into an existing target database. |
| `monitoring/health_check.py` | Pings a list of URLs or ports and reports which ones are down. |
| `monitoring/ssl_expiry_check.py` | Warns when any domain's SSL certificate is close to expiring. |
| `reporting/log_analyzer.py` | Parses application logs and summarizes error counts, slowest endpoints, and top errors. |
| `reporting/api_report.py` | Fetches paginated REST API records and exports a flattened CSV or Excel report. |
| `data/csv_cleaner.py` | Removes duplicates, fixes formats, and flags missing values in a messy CSV. |
| `files/duplicate_finder.py` | Hashes files in a directory and reports duplicates. |
| `files/organize_files.py` | Sorts a messy folder into subfolders by file type or date. |
| `scaffolding/bootstrap_project.py` | Creates a new repo with a standard folder structure, `.gitignore`, README, and test setup. |

## Getting started

These commands assume you are in the repository root and are using Linux,
macOS, or WSL 2. Windows users should follow the WSL steps below rather than
running Bash scripts from PowerShell or Command Prompt.

```bash
git clone https://github.com/DerYokoya/devops-toolkit.git
cd devops-toolkit

# Python dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Make the Bash scripts executable
chmod +x bash/**/*.sh
```

### Windows 11 with WSL 2

Follow these steps from the Ubuntu/WSL terminal, not PowerShell. WSL does not
start automatically when you run a script from Windows; you must open Ubuntu
and run the commands there.

1. **Open Ubuntu and choose where the project lives.** Working under your Linux
   home directory (`~/`) avoids the permission and timestamp issues that can
   occur on the mounted Windows drive (`/mnt/c/...`).

   For a fresh checkout:

   ```bash
   mkdir -p "$HOME/code"
   cd "$HOME/code"
   git clone https://github.com/DerYokoya/devops-toolkit.git
   cd devops-toolkit
   ```

   If you already have a Windows checkout with local changes you want to keep,
   copy that folder into WSL instead of cloning a clean copy. Replace
   `YOUR_WINDOWS_USERNAME` and the path with the location of your checkout:

   ```bash
   mkdir -p "$HOME/code"
   cp -a "/mnt/c/Users/YOUR_WINDOWS_USERNAME/path/to/devops-toolkit" "$HOME/code/"
   cd "$HOME/code/devops-toolkit"
   ```

   You can run directly from `/mnt/c/...`, but the launcher will show a warning.
   The Linux-home copy is recommended for normal use.

2. **Install Python and virtual-environment support.** Refresh Ubuntu's package
   lists before installing. This also helps prevent stale package indexes from
   causing `404 Not Found` errors:

   ```bash
   sudo apt update
   sudo apt install python3 python3-pip python3-venv
   ```

   If installation still reports a `404`, run `sudo apt update` again and retry.
   If the refreshed package lists still point to missing files, check the
   Ubuntu repository configuration rather than downloading a package from an
   unofficial source.

3. **Create and activate a virtual environment in your Linux home directory.**
   Run these commands from the repository root:

   ```bash
   mkdir -p "$HOME/.venvs"
   python3 -m venv "$HOME/.venvs/devops-toolkit"
   source "$HOME/.venvs/devops-toolkit/bin/activate"
   ```

   After activation, your prompt usually shows `devops-toolkit`. Install Python
   packages into this environment, not into Ubuntu's system Python:

   ```bash
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

   Use `python -m pip` rather than a bare `pip` command. The virtual environment
   provides pip independently of whether a system-wide `pip` command is on
   `PATH`.

4. **Check the launcher, then open it.** From the repository root, the list
   command should end with `20 of 20 scripts ready.`:

   ```bash
   python3 python/launcher/toolkit_tui.py --list
   python3 python/launcher/toolkit_tui.py
   ```

   In the UI, select a script, enter its arguments if needed, and press `r` to
   run it. For example, select `log_analyzer.py` and enter
   `tests/python/fixtures/app-sample.log`.

### Executable Python scripts

Python files with a shebang (`#!/usr/bin/env python3`) must be executable
because Ruff checks their file mode. When adding or committing one, stage it
with:

```bash
git add --chmod=+x path/to/script.py
```

Verify the mode with:

```bash
git ls-files --stage -- path/to/script.py
```

The file should show mode `100755`, not `100644`. Here, `755` means the
owner can read(4), write(2), and execute(1); everyone else can read(4) and execute(1).
Ordinary Python modules without a shebang do not need executable permission.

### Install the pre-commit hook

Install the repository's pre-commit checks so they run automatically before
each commit:

```bash
printf '#!/usr/bin/env bash\nexec "$(git rev-parse --show-toplevel)/bash/git/pre-commit-check.sh"\n' > .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

The hook checks staged shell and Python files and blocks the commit if a check
fails. To skip it once in an emergency, use `git commit --no-verify`.

## Usage examples

```bash
# Back up a project folder, keeping the last 7 backups
./bash/backup/backup.sh /path/to/project /path/to/backups 7

# Check whether a list of services is up
python3 python/monitoring/health_check.py --urls urls.txt

# Summarize today's application logs
python3 python/reporting/log_analyzer.py /var/log/app.log

# Export a paginated API response (set API_TOKEN when authentication is required)
python3 python/reporting/api_report.py https://api.example.com/v1/issues -o issues.csv

# Create a compressed database dump using standard PGHOST/PGUSER/PGPASSWORD settings
python3 python/backup/pg_backup_restore.py backup --dbname appdb --output-dir /backups
```

Every script supports `--help`. Check `docs/examples/` for sample output.

## Terminal launcher

`python/launcher/toolkit_tui.py` is a terminal UI for the scripts in this repository. It lists every script in the tables above, greys out the ones that are not written yet, and runs the others for real: you see the output as it arrives and can cancel a script while it runs.

```bash
python3 python/launcher/toolkit_tui.py          # open the launcher
python3 python/launcher/toolkit_tui.py --list   # just print which scripts are ready
```

| Key | Action |
|---|---|
| `r` | Run the selected script (a dry run for scripts that change things) |
| `x` | Run for real (asks first) |
| `c` | Cancel the running script |
| `a` / `p` / `b` | Show all / Python / Bash scripts |
| `q` | Quit |

- **Dry run first.** For scripts that move, delete, create, or deploy things, the real run unlocks only after a dry run with the same arguments has succeeded, and it asks for confirmation.
- **Operating system warning.** On Windows without WSL, or any system other than Linux, macOS, and WSL, a warning at the top says the scripts need WSL, Linux, or macOS. Under WSL it also warns when you start it from a Windows drive (`/mnt/c/...`).
- **Root.** `provision-users.sh` needs root for a real run. Start the launcher with `sudo` for that, or run the script from a terminal.
- Scripts run without a keyboard: they cannot wait for input.

## Running on a schedule

Most scripts are designed to run from cron. For example, to run the disk monitor every 15 minutes:

```cron
*/15 * * * * /path/to/devops-toolkit/bash/monitoring/disk-memory-monitor.sh
```

For backup, cleanup, health-check, and reporting schedules, see
[docs/cron-examples.md](docs/cron-examples.md). The cron auditor can compare
installed jobs with cron logs, but most cron daemons log starts rather than
exit codes; it only reports failures when the inspected log explicitly records
a non-zero status or `FAILED` marker.

## Requirements

- Windows 11 with WSL 2, Ubuntu 26.04 LTS
- Bash 4+
- Python 3.10+
- Python packages listed in `requirements.txt`

## Tested environment

Developed and tested on:

- Windows 11 with WSL 2, Ubuntu 26.04 LTS (check with `lsb_release -a`)
- Bash 5.x (`bash --version`), Python 3.x (`python3 --version`)
- CI: GitHub Actions on `ubuntu-latest` (ShellCheck, Ruff, pytest)

Other systems may work but have not been tested.

| Script | Linux | macOS | Notes |
|---|---|---|---|
| `env-check.sh` | tested | needs Bash 4+ | uses `declare -A` |
| `log-rotate.sh`, `backup.sh` | tested | untested | written for Bash 3.2 and BSD `find` |
| `pre-commit-check.sh` | tested | untested | |
| `failed-login-detector.sh` | tested | untested | |
| `disk-memory-monitor.sh` | tested | not supported | needs `free` (Linux only) |
| `cron-audit.sh` | tested | not supported | uses GNU date and Linux cron logs |
| `package-update-check.sh` | tested | not supported | requires apt, dnf, yum, or apk |
| `csv_cleaner.py` | tested | untested | Python 3.12 in CI |
| `duplicate_finder.py` | tested | untested | |
| `organize_files.py` | tested | untested | |
| `health_check.py` | tested | untested | |
| `ssl_expiry_check.py` | tested | untested | |
| `log_analyzer.py` | tested | untested | |
| `api_report.py` | tested | untested | pagination is same-origin and capped |
| `pg_backup_restore.py` | tested | untested | needs PostgreSQL client tools; restore target must exist |
| `bootstrap_project.py` | tested | untested | |
| `toolkit_tui.py` | tested | untested | needs `textual` (in `requirements.txt`) |

### If something fails

1. **Line endings:** this repo enforces `LF` via `.gitattributes`. If an old
   checkout shows errors like `$'\r': command not found`, run `dos2unix` on the file.
2. **File location:** on WSL, work inside your Linux home (`~/`), not `/mnt/c/...`,
   where permissions and timestamps behave differently.
3. **macOS:** the system Bash is 3.2 and `find`, `date` and `touch` are BSD versions;
   install a newer Bash with `brew install bash` if a script needs it.

## Testing

```bash
# Lint Bash scripts
shellcheck bash/**/*.sh

# Run Python tests
pytest tests/python

# Run Bash tests
for test in tests/bash/test_*.sh; do bash "$test"; done
```

GitHub Actions runs both on every push.

## Design principles

- **Safe by default:** scripts use `set -euo pipefail` in Bash and validate input in Python.
- **Dry-run first:** anything destructive (deleting branches, rotating logs) supports a `--dry-run` flag.
- **Readable output:** clear messages and non-zero exit codes on failure, so the scripts work in cron and CI.
- **No hard-coded secrets:** credentials and tokens come from environment variables.

## License

MIT. See [LICENSE](LICENSE).