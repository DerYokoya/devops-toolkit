# Reproducing screenshot demos 2–5

These fixtures use synthetic data. Run the Bash demos from the repository root in Linux, macOS, or WSL. The cron demo uses GNU `date`.

## 2. Cron audit

```bash
bash docs/examples/cron-audit/run-demo.sh
```

The demo supplies its own crontab and generated log. It intentionally reports one recent job, one stale job, and one failed job, so the audit's expected exit status is 1. The wrapper treats that status as a successful demo.

## 3. Package update summary

```bash
bash docs/examples/package-update-check/run-demo.sh
```

The wrapper puts temporary mock `apt`, `apt-get`, and `apt-cache` commands first on `PATH`. It does not refresh the real package index or install/update packages.

## 4. API report and CSV preview

In one terminal, from the repository root, serve the local JSON fixture:

```bash
python3 -m http.server 8765 --directory docs/examples/api-report/mock-api
```

In a second terminal, export and display the CSV:

```bash
python3 python/reporting/api_report.py http://127.0.0.1:8765/v1/issues.json -o issues-demo.csv --no-auth
cat issues-demo.csv
```

The API contains only synthetic issue and owner names. Remove `issues-demo.csv` when you are done.

## 5. PostgreSQL backup/restore dry run

This requires PostgreSQL client tools (`createdb`, `psql`, `pg_dump`, and `pg_restore`) and access to a local PostgreSQL server. Use a disposable server/database; do not point the demo at production.

Create a demo database and load the synthetic rows:

```bash
createdb devops_toolkit_demo
psql --dbname devops_toolkit_demo --file docs/examples/pg-backup-restore/demo.sql
```

Create a valid compressed archive using the toolkit, then validate it with a restore dry run:

```bash
backup_dir="$(mktemp -d)"
python3 python/backup/pg_backup_restore.py backup --dbname devops_toolkit_demo --output-dir "$backup_dir"
archive="$(find "$backup_dir" -type f -name '*.dump.gz' -print -quit)"
python3 python/backup/pg_backup_restore.py --dry-run restore "$archive" --dbname devops_toolkit_demo_restore
```

The dry run validates the archive and does not restore data. PostgreSQL connection settings are read from standard libpq variables such as `PGHOST`, `PGPORT`, and `PGUSER`; keep credentials out of screenshots. The database and temporary backup directory are left in place so you can inspect them.
