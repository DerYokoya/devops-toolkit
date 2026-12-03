#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") [-h|--help] [--log-file FILE] [--since-hours HOURS]

Lists system and user cron jobs, matches them against cron logs, and reports
jobs that have not run recently or have a recorded non-zero exit status.

Options:
  --log-file FILE       Cron log to inspect (default: /var/log/syslog,
                        /var/log/cron, then the systemd journal)
  --since-hours HOURS   Mark jobs stale if not seen within HOURS (default: 24)
  -h, --help            Show this help and exit

The standard cron daemon logs job starts, but usually not their exit codes.
Failures are flagged when the configured log contains an explicit non-zero
exit code/status or a FAILED marker for the command.

Examples:
  ./bash/monitoring/cron-audit.sh
  ./bash/monitoring/cron-audit.sh --since-hours 48 --log-file /var/log/cron
EOF
}

log_file=""
since_hours=24
while (($#)); do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --log-file)
            (($# >= 2)) || { echo "error: --log-file needs a path" >&2; exit 2; }
            log_file="$2"
            shift 2
            ;;
        --since-hours)
            (($# >= 2)) || { echo "error: --since-hours needs a number" >&2; exit 2; }
            since_hours="$2"
            shift 2
            ;;
        -*)
            echo "error: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
        *)
            echo "error: unexpected argument: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ ! "$since_hours" =~ ^[0-9]+$ ]] || ((10#$since_hours < 1)); then
    echo "error: --since-hours must be a positive whole number" >&2
    exit 2
fi
since_hours=$((10#$since_hours))

cleanup_log=0
if [[ -z "$log_file" ]]; then
    for candidate in /var/log/syslog /var/log/cron; do
        if [[ -r "$candidate" ]]; then
            log_file="$candidate"
            break
        fi
    done
fi
if [[ -z "$log_file" ]] && command -v journalctl >/dev/null 2>&1; then
    journal_file="$(mktemp)"
    if journalctl --since "$since_hours hours ago" --no-pager -o short-iso \
        > "$journal_file" 2>/dev/null; then
        log_file="$journal_file"
        cleanup_log=1
    else
        rm -f -- "$journal_file"
        echo "error: could not read cron entries from the systemd journal" >&2
        exit 1
    fi
fi
if [[ -z "$log_file" || ! -r "$log_file" ]]; then
    echo "error: no readable cron log found; pass --log-file FILE" >&2
    exit 1
fi
if ((cleanup_log)); then
    trap 'rm -f -- "$journal_file"' EXIT
fi

declare -a jobs=()
add_job() {
    local owner="$1" schedule="$2" command="$3"
    [[ -n "$command" ]] || return 0
    jobs+=("$owner"$'\t'"$schedule"$'\t'"$command")
}

read_crontab() {
    local file="$1" kind="$2" owner="$3" line schedule user command
    local schedule_fields
    local -a fields
    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line#"${line%%[![:space:]]*}"}"
        [[ -n "$line" && "$line" != \#* ]] || continue
        read -r -a fields <<< "$line"
        schedule_fields=5
        [[ "${fields[0]}" == @* ]] && schedule_fields=1
        if [[ "$kind" == system ]]; then
            if ((${#fields[@]} <= schedule_fields + 1)); then
                continue
            fi
            schedule="${fields[*]:0:schedule_fields}"
            user="${fields[schedule_fields]}"
            command="${fields[*]:schedule_fields+1}"
            add_job "$user" "$schedule" "$command"
        else
            if ((${#fields[@]} <= schedule_fields)); then
                continue
            fi
            schedule="${fields[*]:0:schedule_fields}"
            command="${fields[*]:schedule_fields}"
            add_job "$owner" "$schedule" "$command"
        fi
    done < "$file"
}

system_crontab="${CRON_AUDIT_SYSTEM_CRONTAB:-/etc/crontab}"
if [[ -r "$system_crontab" ]]; then
    read_crontab "$system_crontab" system system
fi
cron_d="${CRON_AUDIT_CRON_D:-/etc/cron.d}"
if [[ -d "$cron_d" ]]; then
    while IFS= read -r -d '' file; do
        if [[ -r "$file" ]]; then
            read_crontab "$file" system system
        fi
    done < <(find "$cron_d" -maxdepth 1 -type f -print0)
fi

crontab_bin="${CRONTAB_BIN:-crontab}"
passwd_file="${CRON_AUDIT_PASSWD_FILE:-/etc/passwd}"
if command -v "$crontab_bin" >/dev/null 2>&1 && [[ -r "$passwd_file" ]]; then
    current_uid=$(id -u)
    if ((current_uid != 0)); then
        echo "warning: run as root to inspect other users' crontabs" >&2
        usernames="${USER:-$(id -un)}"
    else
        usernames=$(cut -d: -f1 "$passwd_file")
    fi
    while IFS= read -r username; do
        [[ -n "$username" ]] || continue
        if ((current_uid == 0)); then
            user_jobs="$("$crontab_bin" -l -u "$username" 2>/dev/null || true)"
        else
            user_jobs="$("$crontab_bin" -l 2>/dev/null || true)"
        fi
        if [[ -n "$user_jobs" ]]; then
            parsed_file="$(mktemp)"
            printf '%s\n' "$user_jobs" > "$parsed_file"
            read_crontab "$parsed_file" user "$username"
            rm -f -- "$parsed_file"
        fi
    done <<< "$usernames"
else
    echo "warning: cannot enumerate user crontabs (crontab or passwd file unavailable)" >&2
fi

if ((${#jobs[@]} == 0)); then
    echo "No cron jobs found."
    exit 0
fi

printf 'Cron job audit (stale after %s hour(s); log: %s)\n' "$since_hours" "$log_file"
printf '%-12s %-18s %-20s %-8s %s\n' "STATUS" "LAST RUN" "OWNER" "SCHEDULE" "COMMAND"
attention=0
now=$(date +%s)

for job in "${jobs[@]}"; do
    IFS=$'\t' read -r owner schedule command <<< "$job"
    last_epoch=0
    last_text="-"
    latest_event_failed=0
    latest_failure_code=""
    while IFS= read -r log_line; do
        [[ "$log_line" == *"$command"* ]] || continue
        lower_line="${log_line,,}"
        line_failure_code=""
        if [[ "$lower_line" =~ exit[[:space:]]+(code|status)[=:[:space:]]*([1-9][0-9]*) ]]; then
            line_failure_code="${BASH_REMATCH[2]}"
        elif [[ "$lower_line" =~ status=([1-9][0-9]*) ]]; then
            line_failure_code="${BASH_REMATCH[1]}"
        elif [[ "$lower_line" == *failed* ]]; then
            line_failure_code="failed"
        fi
        read -r log_month log_day log_time _ <<< "$log_line"
        syslog_date=0
        if [[ "$log_month" =~ ^[A-Z][a-z]{2}$ && "$log_day" =~ ^[0-9]+$ ]]; then
            syslog_date=1
            log_year=$(date +%Y)
            log_date="$log_month $log_day $log_year $log_time"
        else
            log_date="$log_month"
        fi
        timestamp=$(date -d "$log_date" +%s 2>/dev/null || true)
        if ((syslog_date)) && [[ "$timestamp" =~ ^[0-9]+$ ]] && ((timestamp > now)); then
            log_date="$log_month $log_day $((log_year - 1)) $log_time"
            timestamp=$(date -d "$log_date" +%s 2>/dev/null || true)
        fi
        if [[ "$timestamp" =~ ^[0-9]+$ ]]; then
            if ((timestamp >= last_epoch)); then
                last_epoch=$timestamp
                last_text="$(date -d "@$timestamp" '+%Y-%m-%d %H:%M')"
                if [[ -n "$line_failure_code" ]]; then
                    latest_event_failed=1
                    latest_failure_code="$line_failure_code"
                else
                    latest_event_failed=0
                    latest_failure_code=""
                fi
            fi
        fi
    done < "$log_file"

    if ((latest_event_failed)); then
        status="FAILED($latest_failure_code)"
        attention=1
    elif ((last_epoch == 0 || now - last_epoch > since_hours * 3600 || last_epoch > now)); then
        status="STALE"
        attention=1
    else
        status="RECENT"
    fi
    printf '%-12s %-18s %-20s %-8s %s\n' \
        "$status" "$last_text" "$owner" "$schedule" "$command"
done

if ((attention)); then
    echo "One or more jobs need attention."
    exit 1
fi
echo "All cron jobs have recent execution records; the log may not contain exit statuses."
