#!/usr/bin/env bash
# Recording script for the devops-toolkit demo.
#
# Prerequisites (run once before recording):
#   bash demo/setup_demo.sh
#   chmod +x bash/*/*.sh   # fresh clones lack the execute bit
#   # Postgres segment needs the demoapp db loaded (see demo/DEMO.md)
#
# Usage: run this script in a maximized terminal while recording.
# The interactive TUI scene is intentionally skipped (to be done manually).
#
# NOTE: some commands exit non-zero on purpose (health check finds a dead
# port, monitor alerts). That is expected; the script continues regardless.

say() { printf '\n\033[1;36m=== %s ===\033[0m\n' "$1"; sleep 1; }

# Usage: bash demo/recording-script.sh [--from SCENE]
#   --from 3  skip scenes 1-2 (record those with demo/manual-scenes.sh first)
#   A bare scene number is also accepted for backwards compatibility.
FROM=1
if [[ $# -eq 1 && "$1" =~ ^[0-9]+$ ]]; then
    FROM="$1"
elif [[ $# -eq 2 && "$1" == "--from" && "$2" =~ ^[0-9]+$ ]]; then
    FROM="$2"
elif [[ $# -ne 0 ]]; then
    printf 'Usage: bash demo/recording-script.sh [--from SCENE]\n' >&2
    exit 2
fi

if (( FROM <= 2 )); then

say "SCENE 1 — Intro"
# "Devops Toolkit: 20 small scripts that replace manual, error-prone ops tasks."
ls
sleep 2
head -40 README.md
sleep 3

say "SCENE 2 — Terminal UI (manual)"
# PAUSE RECORDING FLOW: run this by hand, it's interactive.
#   python3 python/launcher/toolkit_tui.py --list
#   python3 python/launcher/toolkit_tui.py
# In the UI: select log_analyzer.py, type demo-data/logs/app.log, press r, press q.
sleep 1

fi

say "SCENE 3 — Monitoring"
# "Health checks ping your services — the dead port shows clean error handling."
python3 python/monitoring/health_check.py --file demo-data/urls.txt --timeout 3
sleep 3

# "SSL expiry warns before certificates lapse."
python3 python/monitoring/ssl_expiry_check.py -f demo-data/urls-https.txt --warn-days 30
sleep 3

# "Bash side: disk and memory alerts — this forced run shows the alert firing."
./bash/monitoring/disk-memory-monitor.sh 1 1
sleep 3

# "Failed-login detection ranks the offending IPs."
./bash/monitoring/failed-login-detector.sh demo-data/logs/auth.log 3
sleep 3

# "Cron audit flags jobs that failed or haven't run recently."
./bash/monitoring/cron-audit.sh
sleep 3

say "SCENE 4 — Log analysis"
# "Summarizes errors, slowest endpoints, and top error messages."
python3 python/reporting/log_analyzer.py demo-data/logs/app.log -n 5
sleep 3
python3 python/reporting/log_analyzer.py demo-data/logs/app.log -d 2026-11-11
sleep 3

say "SCENE 5 — API report"
# "A paginated REST API flattened into a CSV report."
( cd docs/examples/api-report/mock-api && python3 -m http.server 8901 & echo $! > /tmp/demo-api.pid )
sleep 2
python3 python/reporting/api_report.py http://127.0.0.1:8901/v1/issues.json \
    -o demo-data/issues.csv --no-auth
sleep 2
cat demo-data/issues.csv
sleep 3
kill "$(cat /tmp/demo-api.pid)" 2>/dev/null || true

say "SCENE 6 — Data cleaning"
# "Messy CSV in, clean CSV out — dupes dropped, dates normalized, bad rows quarantined."
python3 python/data/csv_cleaner.py demo-data/data/contacts.csv --date-column signup_date
sleep 2
cat demo-data/data/contacts.cleaned.csv
sleep 2
cat demo-data/data/contacts.rejected.csv
sleep 3

say "SCENE 7 — File tools"
# "Finds duplicate files by hash."
python3 python/files/duplicate_finder.py demo-data/messy-files
sleep 3

# "Organize is a dry run by default — nothing moves without --apply."
python3 python/files/organize_files.py demo-data/messy-files
sleep 3
python3 python/files/organize_files.py demo-data/messy-files --apply
sleep 2
ls demo-data/messy-files
sleep 3

say "SCENE 8 — Scaffolding"
# "One command scaffolds a new project: structure, gitignore, README, license, tests."
python3 python/scaffolding/bootstrap_project.py demo-data/new-project --name demo-app --dry-run
sleep 2
python3 python/scaffolding/bootstrap_project.py demo-data/new-project --name demo-app
sleep 2
find demo-data/new-project -type f | sort
sleep 3

say "SCENE 9 — Backup & log rotate"
# "Timestamped archives with retention — dry run first, then for real."
./bash/backup/backup.sh demo-data/project demo-data/backups 3
sleep 2
./bash/backup/backup.sh --apply demo-data/project demo-data/backups 3
sleep 2
ls -lh demo-data/backups
sleep 3

# "Log rotate compresses mid-age logs and deletes ancient ones."
( cd demo-data && bash ../bash/backup/log-rotate.sh 7 14 )
sleep 2
( cd demo-data && bash ../bash/backup/log-rotate.sh --apply 7 14 )
sleep 2
( cd demo-data && ls logs )
sleep 3

say "SCENE 10 — Git helpers"
# "Stale branch cleaner: dry run lists merged and untouched branches."
( cd demo-data/stale-repo && ../../bash/git/stale-branch-cleaner.sh --local-only --no-fetch --months 6 )
sleep 3
( cd demo-data/stale-repo && ../../bash/git/pre-commit-check.sh )
sleep 3

say "SCENE 11 — Admin & deploy"
# "Environment preflight before deploys."
./bash/deployment/env-check.sh
sleep 3

# "Deploy script — we show its contract; a real run needs npm, pm2, db-migrate."
./bash/deployment/deploy.sh --help
sleep 3

# "User provisioning is dry-run by default; real runs need root."
./bash/admin/provision-users.sh --dry-run demo-data/users.txt
sleep 3

# "Package update check . Deterministic demo output (real run needs root/apt)."
bash docs/examples/package-update-check/run-demo.sh
sleep 3

say "SCENE 12 — PostgreSQL backup & restore"
# "Real pg_dump backup into a compressed, verified archive."
python3 python/backup/pg_backup_restore.py backup --dbname demoapp --output-dir demo-data/backups
sleep 2
ls -lh demo-data/backups/demoapp-*.dump.gz
sleep 3

# "Restore validates the archive before touching anything."
ARCHIVE=""
for candidate in demo-data/backups/demoapp-*.dump.gz; do
    [[ -f "$candidate" ]] || continue
    if [[ -z "$ARCHIVE" || "$candidate" -nt "$ARCHIVE" ]]; then
        ARCHIVE="$candidate"
    fi
done
if [[ -z "$ARCHIVE" ]]; then
    echo "No demo backup archive found in demo-data/backups" >&2
    exit 1
fi
python3 python/backup/pg_backup_restore.py --dry-run restore "$ARCHIVE" --dbname demoapp
sleep 3

# Optional mic-drop (uncomment to include on camera):
# psql -d demoapp -c 'DROP TABLE demo_tasks;'
# psql -d demoapp -c 'TABLE demo_tasks;'
# python3 python/backup/pg_backup_restore.py restore "$ARCHIVE" --dbname demoapp --clean --yes
# psql -d demoapp -c 'TABLE demo_tasks;'

say "SCENE 13 — Outro"
# "All 20 scripts, CI-tested, example output in docs/examples. Clone it and try it."
python3 python/launcher/toolkit_tui.py --list
sleep 3

say "Done! End of the demo."
