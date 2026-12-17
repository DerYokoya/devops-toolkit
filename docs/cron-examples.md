# Cron job examples

Use absolute paths in cron entries. Cron does not load an interactive shell
profile, and its environment is intentionally small. Create log directories in
advance and make sure the cron user can write to them.

Edit the current user's crontab with `crontab -e`. System jobs that need root
can go in root's crontab or in `/etc/cron.d/` with an explicit user field.

## Run toolkit scripts

```cron
# Check disk and memory every 15 minutes; the script writes alerts to its own log.
*/15 * * * * /opt/devops-toolkit/bash/monitoring/disk-memory-monitor.sh 90 80 >/dev/null 2>&1

# Rotate old application logs every day at 01:10.
10 1 * * * /opt/devops-toolkit/bash/backup/log-rotate.sh 14 90 --apply >>/var/log/devops-log-rotate.log 2>&1

# Create a PostgreSQL dump at 02:30. Configure PGHOST, PGUSER and other libpq
# variables in a root-readable environment file or the cron service environment.
30 2 * * * /opt/devops-toolkit/.venv/bin/python /opt/devops-toolkit/python/backup/pg_backup_restore.py backup --dbname appdb --output-dir /var/backups/postgres >>/var/log/pg-backup.log 2>&1

# Refresh package indexes and report updates every Monday at 06:00 (root crontab).
0 6 * * 1 /opt/devops-toolkit/bash/admin/package-update-check.sh >>/var/log/package-updates.log 2>&1

# Export URL health metrics every 5 minutes for Prometheus' textfile collector.
# Point --output inside node_exporter's textfile_collector directory.
*/5 * * * * /opt/devops-toolkit/.venv/bin/python /opt/devops-toolkit/python/monitoring/metrics_export.py --file /etc/devops-toolkit/urls.txt -o /var/lib/node_exporter/textfile_collector/toolkit.prom >>/var/log/metrics-export.log 2>&1

# Or push the same checks to a Pushgateway instead of a .prom file.
*/5 * * * * /opt/devops-toolkit/.venv/bin/python /opt/devops-toolkit/python/monitoring/metrics_export.py --file /etc/devops-toolkit/urls.txt --push http://localhost:9091 --job edge >>/var/log/metrics-export.log 2>&1

# Export a weekly API report. The root-owned wrapper loads API_TOKEN from a
# protected environment file; never put the token directly in this entry.
0 7 * * 1 /usr/local/sbin/export-weekly-issues >>/var/log/api-report.log 2>&1
```

For example, `/usr/local/sbin/export-weekly-issues` can load a protected
environment file and then `exec` the toolkit:

```sh
#!/bin/sh
set -a
. /etc/devops-toolkit/api.env
set +a
exec /opt/devops-toolkit/.venv/bin/python \
  /opt/devops-toolkit/python/reporting/api_report.py \
  https://api.example.com/v1/issues \
  --output /var/reports/issues-weekly.csv
```

The examples that change files or databases should be tested manually first.
The backup command requires `PGHOST`, `PGUSER`, and any other connection
settings to be available to cron; do not put passwords directly in a crontab.
Restores are intentionally not scheduled here: they overwrite data and should
be run deliberately against a verified target database.

The cron auditor uses one configurable age threshold for every job. Choose
`--since-hours` to exceed the longest interval between expected runs (for
example, use at least 192 for a weekly job); otherwise less-frequent jobs will
be reported as stale even when their schedule is normal.

## General-purpose cron patterns

```cron
# Run a command every five minutes.
*/5 * * * * /usr/local/bin/check-service

# Run at 04:15 every day and append both output streams to a log.
15 4 * * * /usr/local/bin/daily-report >>/var/log/daily-report.log 2>&1

# Run a weekly cleanup on Sunday at 03:00.
0 3 * * 0 /usr/local/bin/cleanup-old-files

# Prevent overlapping runs when the previous execution is still active.
*/10 * * * * /usr/bin/flock -n /run/lock/service-check.lock /usr/local/bin/check-service

# Run only on weekdays during the first five minutes of each hour.
0-5 * * * 1-5 /usr/local/bin/check-work-queue
```

Standard cron has five schedule fields: minute, hour, day of month, month, and
day of week. Use `crontab -l` to inspect the current user's entries and
`crontab -e` to edit them. A cron expression calculator can help verify a
schedule before installing it.
