#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$ROOT/bash/monitoring/cron-audit.sh"
TEMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TEMP_DIR"' EXIT

fail() {
    echo "FAIL: $1" >&2
    exit 1
}

assert_contains() {
    [[ "$1" == *"$2"* ]] || fail "expected output to contain: $2"
}

mkdir -p "$TEMP_DIR/bin" "$TEMP_DIR/cron.d"
cat > "$TEMP_DIR/passwd" <<'EOF'
alice:x:1000:1000::/home/alice:/bin/bash
EOF
cat > "$TEMP_DIR/system-crontab" <<'EOF'
* * * * * root /usr/bin/system-job
EOF
cat > "$TEMP_DIR/cron.d/jobs" <<'EOF'
@daily root /usr/bin/daily-job
EOF
cat > "$TEMP_DIR/bin/crontab" <<'EOF'
#!/usr/bin/env bash
if [[ "$*" == "-l -u alice" ]]; then
    printf '*/5 * * * * /usr/bin/user-job\n'
fi
EOF
cat > "$TEMP_DIR/bin/id" <<'EOF'
#!/usr/bin/env bash
if [[ "$1" == -u ]]; then
    echo 0
else
    exit 2
fi
EOF
chmod +x "$TEMP_DIR/bin/crontab" "$TEMP_DIR/bin/id"

recent="$(date '+%b %e %T')"
{
    printf '%s host CRON[1]: (root) CMD (/usr/bin/system-job)\n' "$recent"
    printf '%s host CRON[2]: (alice) CMD (/usr/bin/user-job)\n' "$recent"
    printf '%s host CRON[3]: (root) CMD (/usr/bin/daily-job)\n' "$recent"
} > "$TEMP_DIR/cron.log"

common_env=(
    "PATH=$TEMP_DIR/bin:$PATH"
    "CRON_AUDIT_SYSTEM_CRONTAB=$TEMP_DIR/system-crontab"
    "CRON_AUDIT_CRON_D=$TEMP_DIR/cron.d"
    "CRON_AUDIT_PASSWD_FILE=$TEMP_DIR/passwd"
    "CRON_AUDIT_LOG=$TEMP_DIR/cron.log"
)

if output="$(env "${common_env[@]}" bash "$SCRIPT" --log-file "$TEMP_DIR/cron.log")"; then
    :
else
    fail "recent successful jobs should pass the audit"
fi
assert_contains "$output" "RECENT"
assert_contains "$output" "/usr/bin/system-job"
assert_contains "$output" "/usr/bin/user-job"

printf '%s host CRON[4]: (root) CMD (/usr/bin/system-job) exit status 2\n' "$recent" \
    >> "$TEMP_DIR/cron.log"
if output="$(env "${common_env[@]}" bash "$SCRIPT" --log-file "$TEMP_DIR/cron.log" 2>&1)"; then
    fail "a non-zero execution status should fail the audit"
fi
assert_contains "$output" "FAILED(2)"

printf '%s host CRON[5]: (root) CMD (/usr/bin/system-job)\n' "$recent" \
    >> "$TEMP_DIR/cron.log"
if output="$(env "${common_env[@]}" bash "$SCRIPT" --log-file "$TEMP_DIR/cron.log")"; then
    :
else
    fail "a newer execution record should supersede an earlier failure"
fi

if bash "$SCRIPT" --since-hours 0 --log-file "$TEMP_DIR/cron.log" >/dev/null 2>&1; then
    fail "zero hours should be rejected"
fi

echo "PASS: cron-audit.sh"
