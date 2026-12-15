# Demo recording script

A scene-by-scene walkthrough for recording a full demo of devops-toolkit.
Every command is copy-pasteable and safe: nothing outside `demo-data/` is
touched, and every destructive script runs as a dry run first.

## Before you record

```bash
# From WSL (Ubuntu) on Windows — not PowerShell, not /mnt/c
git clone https://github.com/DerYokoya/devops-toolkit.git
cd devops-toolkit

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

bash demo/setup_demo.sh          # builds demo-data/
python3 python/launcher/toolkit_tui.py --list   # expect "20 of 20 scripts ready."
```

Recording tips:

- Font: a readable monospace font, ~18-20pt, dark theme.
- `clear` between scenes; slow down on the interesting output.
- The toolkit TUI is mouse/keyboard driven — record it last or in a separate take.

---

## Scene 1 — Intro (30s)

Show the repo root and README:

```bash
ls
head -40 README.md
```

**Say:** "Devops Toolkit is 20 small Bash and Python scripts that replace
manual, error-prone ops tasks — backups, monitoring, log analysis, file
cleanup — each one repeatable, logged, and safe to schedule."

## Scene 2 — Python toolkit TUI (1 min)

```bash
python3 python/launcher/toolkit_tui.py --list
python3 python/launcher/toolkit_tui.py
```

In the UI: arrow to `log_analyzer.py`, type `demo-data/logs/app.log`, press `r`.
Show live output, then `q` to quit.

**Say:** "Every script is also reachable from a terminal UI — dry run first,
real run behind a confirmation."

## Scene 3 — Health & SSL monitoring (1 min)

```bash
python3 python/monitoring/health_check.py --file demo-data/urls.txt --timeout 3
python3 python/monitoring/ssl_expiry_check.py -f demo-data/urls-https.txt --warn-days 30
```

The `http://127.0.0.1:9` entry fails on purpose — point out the error handling.

## Scene 4 — Log analysis (1 min)

```bash
python3 python/reporting/log_analyzer.py demo-data/logs/app.log -n 5
python3 python/reporting/log_analyzer.py demo-data/logs/app.log -d 2026-11-11
```

## Scene 5 — Reporting from an API (1 min)

Terminal 1 — serve the bundled mock API:

```bash
cd docs/examples/api-report/mock-api && python3 -m http.server 8901
```

Terminal 2:

```bash
cd ../../..
python3 python/reporting/api_report.py http://127.0.0.1:8901/v1/issues.json \
    -o demo-data/issues.csv --no-auth
cat demo-data/issues.csv
```

Ctrl+C the server afterwards.

## Scene 6 — Data cleaning (1 min)

```bash
python3 python/data/csv_cleaner.py demo-data/data/contacts.csv \
    --date-column signup_date
cat demo-data/data/contacts.cleaned.csv
cat demo-data/data/contacts.rejected.csv
```

**Say:** "Duplicates removed, dates normalized, unparseable rows quarantined."

## Scene 7 — File tools (1.5 min)

```bash
python3 python/files/duplicate_finder.py demo-data/messy-files
python3 python/files/organize_files.py demo-data/messy-files          # dry run
python3 python/files/organize_files.py demo-data/messy-files --apply  # for real
ls demo-data/messy-files
```

## Scene 8 — Project scaffolding (45s)

```bash
python3 python/scaffolding/bootstrap_project.py demo-data/new-project \
    --name demo-app --dry-run
python3 python/scaffolding/bootstrap_project.py demo-data/new-project \
    --name demo-app
find demo-data/new-project -type f | sort
```

## Scene 9 — Backup & restore (1.5 min)

```bash
# project backup with retention — dry run, then apply
./bash/backup/backup.sh demo-data/project demo-data/backups 3
./bash/backup/backup.sh --apply demo-data/project demo-data/backups 3
ls -lh demo-data/backups

# log rotation — run from demo-data so ./logs resolves
cd demo-data
bash ../bash/backup/log-rotate.sh 7 14            # dry run
bash ../bash/backup/log-rotate.sh --apply 7 14
ls logs
cd ..
```

Point out: `app-old-2.log` (10 days) got compressed into a `.tar.gz`,
`app-old-3.log` (15 days) was deleted, `app-old-1.log` and the recent logs
untouched.

## Scene 10 — Monitoring (1 min)

```bash
# real thresholds first
./bash/monitoring/disk-memory-monitor.sh 95 95
# then force the alert path so viewers see it fire
./bash/monitoring/disk-memory-monitor.sh 1 1
./bash/monitoring/failed-login-detector.sh demo-data/logs/auth.log 3
```

## Scene 11 — Git helpers (1 min)

```bash
cd demo-data/stale-repo
../../bash/git/stale-branch-cleaner.sh --local-only --months 6
../../bash/git/pre-commit-check.sh
cd ../..
```

The cleaner lists `feature/merged` (merged) and `feature/stale` (400 days old).
Add `--delete` to show it asks for confirmation — answer `n` on camera.

## Scene 12 — Deployment & provisioning dry runs (1 min)

```bash
./bash/deployment/env-check.sh
./bash/deployment/deploy.sh --help        # needs npm/pm2/db-migrate for a real run
./bash/admin/provision-users.sh demo-data/users.txt
./bash/admin/package-update-check.sh      # or: bash docs/examples/package-update-check/run-demo.sh
./bash/monitoring/cron-audit.sh           # or: bash docs/examples/cron-audit/run-demo.sh
```

**Say:** "Provisioning and package checks default to dry run — real changes
need `--apply` and, for users, root."

## Scene 13 — PostgreSQL backup (30s)

```bash
python3 python/backup/pg_backup_restore.py --help
python3 python/backup/pg_backup_restore.py backup --dbname appdb \
    --output-dir demo-data/backups --dry-run
```

If you have a local Postgres, do a real `backup` + `restore` instead — it's
the most impressive segment. Otherwise `--help` plus narration is fine.

## Scene 14 — Outro (30s)

```bash
python3 python/launcher/toolkit_tui.py --list
git status --short
```

**Say:** "All 20 scripts, tested in CI, documented with example output under
`docs/examples/`. Clone it, run `setup_demo.sh`, and try it yourself."

---

## If something fails on camera

- `urls.txt` checks need internet — keep `--timeout 3` short. On Windows Python,
  `ssl_expiry_check` can fail with "unable to get local issuer certificate";
  run it inside WSL where system certs work.
- `cron-audit.sh` and `package-update-check.sh` behave differently per distro;
  the `docs/examples/*/run-demo.sh` scripts give deterministic output everywhere.
- `deploy.sh` real runs need `npm`, `db-migrate`, `pm2`, `flock` — dry-run/help only
  unless your machine has the full toolchain.
- `provision-users.sh` needs `getent`/`useradd` (present on Ubuntu/WSL, absent on
  Git Bash) — run the demo inside WSL.
- Re-run `bash demo/setup_demo.sh` any time to reset `demo-data/`.
