![Status](https://img.shields.io/badge/status-complete-brightgreen)
[![Latest Release](https://img.shields.io/github/v/release/DerYokoya/devops-toolkit?display_name=tag)](https://github.com/DerYokoya/devops-toolkit/releases/latest)
![Shell Check](https://github.com/DerYokoya/devops-toolkit/actions/workflows/shellcheck.yml/badge.svg?branch=main)
![Python Check](https://github.com/DerYokoya/devops-toolkit/actions/workflows/python.yml/badge.svg?branch=main)
![macOS Check](https://github.com/DerYokoya/devops-toolkit/actions/workflows/macos.yml/badge.svg?branch=main)

# DevOps Toolkit

Small Bash and Python scripts that automate repetitive system, deployment, and monitoring tasks.

![DevOps Toolkit terminal launcher](docs/screenshots/toolkit-launcher.png)

Explore the [reporting dashboard](dashboard/index.html) with built-in sample data, or open it locally to view your own reports.

The first preview release is [v0.1.0](https://github.com/DerYokoya/devops-toolkit/releases/tag/v0.1.0). See [Releases](https://github.com/DerYokoya/devops-toolkit/releases) for source downloads and release notes.

- **Bash** for quick command-line glue work.
- **Python** for anything that needs parsing, APIs, or real error handling.

Each script replaces a manual, error-prone task with something repeatable, logged, and safe to run on a schedule.

## Demo video

**DevOps Toolkit: A Walkthrough**

https://github.com/user-attachments/assets/a106adb5-d504-4cd8-8fcc-d12cee1f7e1a

## Contents

- [Demo video](#demo-video)
- [Architecture](#architecture)
- [Reporting dashboard](#reporting-dashboard)
- [Quick start](#quick-start)
- [What's included](#whats-included)
- [Usage](#usage)
- [Terminal launcher](#terminal-launcher)
- [Running on a schedule](#running-on-a-schedule)
- [Platform support](#platform-support)
- [Development](#development)
- [Design principles](#design-principles)
- [Repository structure](#repository-structure)
- [License](#license)

---

## Architecture

```mermaid
flowchart LR
    U[User or scheduler] --> L[Terminal launcher]
    U --> C[Command line]
    L --> B[Bash scripts]
    L --> P[Python scripts]
    C --> B
    C --> P
    B --> O[System tasks and output]
    P --> R[Reports and exports]
    P --> O
    R --> D[Local reporting dashboard]
```

## Reporting dashboard

![Reporting dashboard showing sample logs, metrics, and charts](docs/screenshots/reporting-dashboard.png)

Open [dashboard/index.html](dashboard/index.html) in a browser. It starts with example application logs. Choose a JSON-lines log or a CSV exported by `api_report.py` to explore your own data. Files are processed in the browser and are not uploaded.

The log view shows record counts, error rate, average duration, endpoint latency and frequent errors. The CSV view shows record and column counts, a column distribution and a searchable preview. Use **Load sample** to return to the example. The dashboard works offline without installing dependencies.

To run the dashboard's automated checks with Node.js 18 or newer, use `node --test tests/dashboard/dashboard.test.cjs`.

---

## Quick start

**You need:** Linux, macOS, or WSL 2 (Windows users: see [Windows setup](#windows-11-with-wsl-2)), Bash 4+, Python 3.10+.

```bash
git clone https://github.com/DerYokoya/devops-toolkit.git
cd devops-toolkit

# Python dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Make the Bash scripts executable
chmod +x bash/**/*.sh

# Check everything is ready (should end with "21 of 21 scripts ready.")
python3 python/launcher/toolkit_tui.py --list
```

Every script supports `--help`. Sample output lives in [`docs/examples/`](docs/examples/).

### Windows 11 with WSL 2

Run these steps from the **Ubuntu/WSL terminal**, not PowerShell. WSL does not start automatically when you run a script from Windows.

**1. Choose where the project lives.** Use your Linux home (`~/`), not `/mnt/c/...`. The Windows drive causes permission and timestamp issues, and the launcher will warn you if you run from it.

```bash
mkdir -p "$HOME/code"
cd "$HOME/code"
git clone https://github.com/DerYokoya/devops-toolkit.git
cd devops-toolkit
```

<details>
<summary>I already have a Windows checkout with local changes</summary>

Copy it into WSL instead of cloning. Replace `YOUR_WINDOWS_USERNAME` and the path with your own:

```bash
mkdir -p "$HOME/code"
cp -a "/mnt/c/Users/YOUR_WINDOWS_USERNAME/path/to/devops-toolkit" "$HOME/code/"
cd "$HOME/code/devops-toolkit"
```

</details>

**2. Install Python and venv support.**

```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv
```

<details>
<summary>Getting a <code>404 Not Found</code> error?</summary>

Run `sudo apt update` again and retry. If it persists, check your Ubuntu repository configuration rather than downloading the package from an unofficial source.

</details>

**3. Create a virtual environment** (from the repository root) and install packages into it, not into Ubuntu's system Python.

```bash
mkdir -p "$HOME/.venvs"
python3 -m venv "$HOME/.venvs/devops-toolkit"
source "$HOME/.venvs/devops-toolkit/bin/activate"

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Use `python -m pip` rather than a bare `pip`; the virtual environment then provides pip regardless of what is on `PATH`.

**4. Check the launcher, then open it.**

```bash
python3 python/launcher/toolkit_tui.py --list   # should end with "21 of 21 scripts ready."
python3 python/launcher/toolkit_tui.py
```

In the UI, select a script, type its arguments if needed, and press `r`. Try `log_analyzer.py` with `tests/python/fixtures/app-sample.log`.

### Local test services with Docker

`compose.yaml` starts a throwaway PostgreSQL database and a mock REST API so the
backup and reporting scripts can be tried end-to-end without external services.
Requires Docker with the Compose plugin.

```bash
docker compose up -d          # start both services
docker compose down           # stop them (add -v to wipe the database)
```

```bash
# Export all 12 mock records across 3 pages
python3 python/reporting/api_report.py http://localhost:8000/items -o items.csv --no-auth

# Check a healthy endpoint and one that always fails
python3 python/monitoring/health_check.py http://localhost:8000/health http://localhost:8000/broken

# Back up the demo database, then restore it
PGHOST=localhost PGPORT=5432 PGUSER=toolkit PGPASSWORD=toolkit \
  python3 python/backup/pg_backup_restore.py backup --dbname toolkit_demo --output-dir backups
```

The mock API (`demo/mock_api.py`, stdlib only) serves `/items` (paginated JSON),
`/health` (200), and `/broken` (always 500). PostgreSQL exposes `toolkit_demo` on
`localhost:5432` with the credentials above, and `docker/initdb/` seeds a
`sample_items` table on first start.

---

## What's included

### Bash scripts (`bash/`)

| Script | What it does |
|---|---|
| `backup/backup.sh` | Copies a project folder to a timestamped archive and keeps only the last N backups. |
| `backup/log-rotate.sh` | Compresses and archives logs older than a set number of days, and deletes the oldest. |
| `monitoring/disk-memory-monitor.sh` | Alerts when disk or memory usage passes a threshold. |
| `monitoring/failed-login-detector.sh` | Scans auth logs for repeated failed SSH attempts and lists the offending IPs. |
| `monitoring/cron-audit.sh` | Lists scheduled jobs and flags any that failed or have not run recently. |
| `deployment/deploy.sh` | Pulls the latest code, installs dependencies, runs migrations, and restarts the service. |
| `deployment/env-check.sh` | Verifies required tools, versions, and environment variables before a project runs. |
| `git/stale-branch-cleaner.sh` | Finds and deletes Git branches that are merged or untouched for months. |
| `git/pre-commit-check.sh` | Runs the linter and tests before each commit and blocks it on failure. |
| `admin/package-update-check.sh` | Lists outdated system packages and marks security updates where the package manager reports them. |
| `admin/provision-users.sh` | Creates users, sets permissions, and adds SSH keys from a single list. |

### Python scripts (`python/`)

| Script | What it does |
|---|---|
| `backup/pg_backup_restore.py` | Creates compressed PostgreSQL dumps and restores them into an existing database. |
| `monitoring/health_check.py` | Pings a list of URLs or ports and reports which are down. |
| `monitoring/ssl_expiry_check.py` | Warns when a domain's SSL certificate is close to expiring. |
| `monitoring/metrics_export.py` | Checks URLs and writes the results as Prometheus metrics (textfile `.prom` or Pushgateway). |
| `reporting/log_analyzer.py` | Summarizes error counts, slowest endpoints, and top errors from application logs. |
| `reporting/api_report.py` | Fetches paginated REST API records and exports a flattened CSV or Excel report. |
| `data/csv_cleaner.py` | Removes duplicates, fixes formats, and flags missing values in a messy CSV. |
| `files/duplicate_finder.py` | Hashes files in a directory and reports duplicates. |
| `files/organize_files.py` | Sorts a messy folder into subfolders by file type or date. |
| `scaffolding/bootstrap_project.py` | Creates a new repo with a standard folder structure, `.gitignore`, README, and test setup. |

---

## Usage

```bash
# Back up a project folder, keeping the last 7 backups
./bash/backup/backup.sh /path/to/project /path/to/backups 7

# Check whether a list of services is up
python3 python/monitoring/health_check.py --urls urls.txt

# Export the same checks as Prometheus metrics for node_exporter's textfile collector
python3 python/monitoring/metrics_export.py --file urls.txt -o /var/lib/node_exporter/textfile_collector/toolkit.prom

# Or push them to a Pushgateway instead
python3 python/monitoring/metrics_export.py https://example.com --push http://localhost:9091 --job edge --label env=prod

# Summarize application logs
python3 python/reporting/log_analyzer.py /var/log/app.log

# Export a paginated API response (set API_TOKEN if authentication is required)
python3 python/reporting/api_report.py https://api.example.com/v1/issues -o issues.csv

# Dump a database (uses standard PGHOST / PGUSER / PGPASSWORD settings)
python3 python/backup/pg_backup_restore.py backup --dbname appdb --output-dir /backups
```

---

## Terminal launcher

`python/launcher/toolkit_tui.py` is a terminal UI for every script above. Scripts that are not written yet are greyed out; the rest run for real, with live output and the ability to cancel mid-run.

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

**Good to know**

- **Dry run first.** For scripts that move, delete, create, or deploy things, the real run unlocks only after a dry run with the same arguments succeeds, and it asks for confirmation.
- **No keyboard input.** Scripts run non-interactively and cannot wait for a prompt.
- **Root.** `provision-users.sh` needs root for a real run. Start the launcher with `sudo`, or run the script from a terminal.
- **OS warnings.** You get a warning on Windows without WSL, on unsupported systems, and under WSL when launched from a Windows drive (`/mnt/c/...`).

---

## Running on a schedule

Most scripts are designed for cron. For example, run the disk monitor every 15 minutes:

```cron
*/15 * * * * /path/to/devops-toolkit/bash/monitoring/disk-memory-monitor.sh
```

More schedules for backups, cleanup, health checks, and reporting are in [docs/cron-examples.md](docs/cron-examples.md).

> **Note on failure detection:** `cron-audit.sh` can compare installed jobs with cron logs, but most cron daemons log job *starts*, not exit codes. It reports a failure only when the inspected log explicitly records a non-zero status or a `FAILED` marker.

---

## Platform support

Developed and tested on **Windows 11 + WSL 2 (Ubuntu 26.04 LTS)** with Bash 5.x and Python 3.x. CI runs on GitHub Actions (`ubuntu-latest`) with ShellCheck, the Bash test suite, Ruff, and pytest (Python 3.10 and 3.12), plus a `macos-latest` job that runs the portable subset of the suite on Python 3.12.

#### Why some scripts are Linux-only

Six Bash scripts depend on Linux-specific tooling and are intentionally not portable to macOS:

| Script | Linux dependency |
|---|---|
| `package-update-check.sh` | apt, dnf, yum, or apk — macOS uses `softwareupdate`, a different feature |
| `provision-users.sh` | `useradd`/`getent` — macOS manages users through `dscl`/`sysadminctl` |
| `disk-memory-monitor.sh` | `free` — macOS exposes memory via `vm_stat`/`top` instead |
| `failed-login-detector.sh` | `/var/log/auth.log`/`secure` — macOS uses the unified `log` system |
| `cron-audit.sh` | GNU `date` and Linux cron logs / `journalctl` |
| `stale-branch-cleaner.sh` | GNU `date` |

Porting these would mean writing different scripts that solve different problems, so the project keeps them Linux-only rather than maintaining parallel macOS versions. The macOS CI job skips their tests explicitly (they appear as `SKIP (Linux-only)` in the log), while still linting every file. Portability bugs in the *portable* scripts are what that job exists to catch. If macOS support becomes a real requirement for one of these, the right fix is usually making that single script platform-aware (`uname` check) rather than forking it.

| Script | Linux | macOS | Notes |
|---|---|---|---|
| `env-check.sh` | ✅ tested | needs Bash 4+ | uses `declare -A` |
| `backup.sh` | ✅ tested | ✅ CI tested | written for Bash 3.2 and BSD `find` |
| `log-rotate.sh` | ✅ tested | ✅ CI tested | written for Bash 3.2 and BSD `find` |
| `pre-commit-check.sh` | ✅ tested | ✅ CI tested | |
| `failed-login-detector.sh` | ✅ tested | ❌ Linux only | needs `/var/log/auth.log`/`secure` |
| `disk-memory-monitor.sh` | ✅ tested | ❌ Linux only | needs `free` |
| `cron-audit.sh` | ✅ tested | ❌ Linux only | uses GNU date and Linux cron logs |
| `stale-branch-cleaner.sh` | ✅ tested | ❌ Linux only | uses GNU date |
| `package-update-check.sh` | ✅ tested | ❌ Linux only | requires apt, dnf, yum, or apk |
| `provision-users.sh` | ✅ tested | ❌ Linux only | needs `useradd`/`getent` |
| `csv_cleaner.py` | ✅ tested | ✅ CI tested | Python 3.12 in CI |
| `duplicate_finder.py` | ✅ tested | ✅ CI tested | |
| `organize_files.py` | ✅ tested | ✅ CI tested | |
| `health_check.py` | ✅ tested | ✅ CI tested | |
| `ssl_expiry_check.py` | ✅ tested | ✅ CI tested | |
| `metrics_export.py` | ✅ tested | ✅ CI tested | |
| `log_analyzer.py` | ✅ tested | ✅ CI tested | |
| `api_report.py` | ✅ tested | ✅ CI tested | pagination is same-origin and capped |
| `pg_backup_restore.py` | ✅ tested | ✅ CI tested | needs PostgreSQL client tools; restore target must exist |
| `bootstrap_project.py` | ✅ tested | ✅ CI tested | |
| `toolkit_tui.py` | ✅ tested | ✅ CI tested | needs `textual` (in `requirements.txt`) |

### Troubleshooting

| Symptom | Fix |
|---|---|
| `$'\r': command not found` | Old checkout with Windows line endings. The repo enforces `LF` via `.gitattributes`; run `dos2unix` on the file. |
| Odd permissions or timestamps on WSL | Work inside your Linux home (`~/`), not `/mnt/c/...`. |
| Script fails on macOS | macOS ships Bash 3.2 and BSD `find`/`date`/`touch`. Run `brew install bash` if a script needs a newer Bash. |

---

## Development

### Testing

```bash
shellcheck bash/**/*.sh                                    # lint Bash
pytest tests/python                                        # Python tests
for test in tests/bash/test_*.sh; do bash "$test"; done   # Bash tests
```

GitHub Actions runs all of these on every push.

### Pre-commit hook

Run the repository's checks automatically before each commit:

```bash
printf '#!/usr/bin/env bash\nexec "$(git rev-parse --show-toplevel)/bash/git/pre-commit-check.sh"\n' > .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

The hook checks staged shell and Python files and blocks the commit if anything fails. To skip it once in an emergency: `git commit --no-verify`.

### Executable Python scripts

Python files with a shebang (`#!/usr/bin/env python3`) must be executable, because Ruff checks their file mode. Stage them like this:

```bash
git add --chmod=+x path/to/script.py
git ls-files --stage -- path/to/script.py    # should show mode 100755, not 100644
```

`755` means the owner can read (4), write (2), and execute (1); everyone else can read and execute. Modules without a shebang don't need this.

---

## Design principles

- **Safe by default.** `set -euo pipefail` in Bash, input validation in Python.
- **Dry-run first.** Anything destructive (deleting branches, rotating logs) supports `--dry-run`.
- **Readable output.** Clear messages and non-zero exit codes on failure, so scripts work in cron and CI.
- **No hard-coded secrets.** Credentials and tokens come from environment variables.

---

## Repository structure

```
devops-toolkit/
├── README.md
├── LICENSE
├── requirements.txt
├── compose.yaml                  # local PostgreSQL + mock API for manual testing
├── docker/
│   └── initdb/                   # SQL run by Postgres on first start
├── demo/
│   ├── mock_api.py               # stdlib mock REST API used by compose.yaml
│   └── ...                       # demo/recording scripts
├── .github/workflows/
│   ├── shellcheck.yml            # ShellCheck + Bash tests on every push
│   ├── python.yml                # Ruff lint/format + pytest on Python 3.10 and 3.12
│   └── macos.yml                 # macOS CI: portable test subset on macos-latest
├── bash/
│   ├── backup/                   # backup.sh, log-rotate.sh
│   ├── monitoring/               # disk-memory-monitor.sh, failed-login-detector.sh, cron-audit.sh
│   ├── deployment/               # deploy.sh, env-check.sh
│   ├── git/                      # stale-branch-cleaner.sh, pre-commit-check.sh
│   └── admin/                    # package-update-check.sh, provision-users.sh
├── python/
│   ├── backup/                   # pg_backup_restore.py
│   ├── monitoring/               # health_check.py, ssl_expiry_check.py
│   ├── reporting/                # log_analyzer.py, api_report.py
│   ├── data/                     # csv_cleaner.py
│   ├── files/                    # duplicate_finder.py, organize_files.py
│   ├── scaffolding/              # bootstrap_project.py
│   └── launcher/                 # terminal UI (toolkit_tui.py, app.py, registry.py, runner.py, environment.py)
├── tests/
│   ├── bash/
│   └── python/
└── docs/
    ├── cron-examples.md
    ├── examples/                 # sample output for each script
    └── screenshots/              # screenshots (see below)
```

<details>
<summary>Screenshots</summary>

| Screenshot | Capture |
|---|---|
| [toolkit-launcher.png](docs/screenshots/toolkit-launcher.png) | Launcher list showing all scripts ready, with readable terminal text. |
| [cron-audit-report.png](docs/screenshots/cron-audit-report.png) | Cron audit report with recent, stale, and explicitly failed jobs from sample data. |
| [package-update-summary.png](docs/screenshots/package-update-summary.png) | Package update summary showing normal and security updates. |
| [api-report-export.png](docs/screenshots/api-report-export.png) | API report export completing, plus a small sanitized CSV preview. |
| [postgres-backup-restore.png](docs/screenshots/postgres-backup-restore.png) | PostgreSQL backup/restore dry run on a test database, connection details redacted. |
| [quality-checks.png](docs/screenshots/quality-checks.png) | pytest, Ruff, and ShellCheck all passing (CI or local). |

Repeatable synthetic input and run instructions for screenshots 2–5 are in [docs/examples/reproduce-screenshots-2-to-5.md](docs/examples/reproduce-screenshots-2-to-5.md).

</details>

---

## License

MIT. See [LICENSE](LICENSE).
