#!/usr/bin/env bash
set -Eeuo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$HERE/../../.." && pwd)"
SCRIPT="$ROOT/bash/monitoring/cron-audit.sh"
TEMP_DIR="$(mktemp -d)"
trap 'rm -rf -- "$TEMP_DIR"' EXIT

mkdir -p "$TEMP_DIR/bin" "$TEMP_DIR/cron.d"
printf 'demo:x:1000:1000::/home/demo:/bin/bash\n' > "$TEMP_DIR/passwd"
sed 's/\r$//' "$HERE/system-crontab.txt" > "$TEMP_DIR/system-crontab"
cat > "$TEMP_DIR/bin/crontab" <<'EOF'
#!/usr/bin/env bash
exit 1
EOF
cat > "$TEMP_DIR/bin/id" <<'EOF'
#!/usr/bin/env bash
if [[ "${1:-}" == -u ]]; then
    echo 0
else
    exit 2
fi
EOF
chmod +x "$TEMP_DIR/bin/crontab" "$TEMP_DIR/bin/id"

recent="$(date '+%b %e %T')"
stale="$(date -d '2 days ago' '+%b %e %T')"
{
    printf '%s demo CRON[101]: (root) CMD (/usr/local/bin/demo-recent)\n' "$recent"
    printf '%s demo CRON[102]: (root) CMD (/usr/local/bin/demo-stale)\n' "$stale"
    printf '%s demo CRON[103]: (root) CMD (/usr/local/bin/demo-failed) exit status 2\n' "$recent"
} > "$TEMP_DIR/cron.log"

if PATH="$TEMP_DIR/bin:$PATH" \
    CRON_AUDIT_SYSTEM_CRONTAB="$TEMP_DIR/system-crontab" \
    CRON_AUDIT_CRON_D="$TEMP_DIR/cron.d" \
    CRON_AUDIT_PASSWD_FILE="$TEMP_DIR/passwd" \
    CRONTAB_BIN=crontab \
    bash "$SCRIPT" --since-hours 24 --log-file "$TEMP_DIR/cron.log"; then
    status=0
else
    status=$?
fi

if ((status != 1)); then
    echo "Expected the demo audit to exit 1 because stale/failed jobs need attention." >&2
    exit 1
fi
