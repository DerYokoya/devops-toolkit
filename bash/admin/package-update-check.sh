#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") [-h|--help]

Refreshes the package index, lists available system package updates, and marks
security updates when the package manager can identify them. It does not install
or upgrade packages.

Supported package managers: apt, dnf, yum, and apk.
Run with the privileges required by your package manager (usually root).

Examples:
  ./bash/admin/package-update-check.sh
  sudo ./bash/admin/package-update-check.sh
EOF
}

if (($#)); then
    case "$1" in
        -h|--help) usage; exit 0 ;;
        *) echo "error: unexpected argument: $1" >&2; usage >&2; exit 2 ;;
    esac
fi

if command -v apt-get >/dev/null 2>&1; then
    manager=apt
elif command -v dnf >/dev/null 2>&1; then
    manager=dnf
elif command -v yum >/dev/null 2>&1; then
    manager=yum
elif command -v apk >/dev/null 2>&1; then
    manager=apk
else
    echo "error: no supported package manager found (apt, dnf, yum, or apk)" >&2
    exit 1
fi

updates_file=$(mktemp)
security_file=$(mktemp)
trap 'rm -f -- "$updates_file" "$security_file"' EXIT

printf 'Package update audit (%s)\n' "$manager"
case "$manager" in
    apt)
        apt-get update
        apt list --upgradable 2>/dev/null | sed '1d' > "$updates_file"
        while IFS= read -r entry; do
            [[ -n "$entry" ]] || continue
            package="${entry%%/*}"
            if [[ "$entry" =~ (^|[-/])security([-/]|$) ]]; then
                marker="SECURITY"
            else
                origins=$(apt-cache policy "$package" 2>/dev/null || true)
                if grep -Eiq 'security|/updates' <<< "$origins"; then
                    marker="SECURITY"
                else
                    marker="update"
                fi
            fi
            printf '  %-8s %s\n' "$marker" "$entry"
        done < "$updates_file"
        ;;
    dnf|yum)
        "$manager" makecache
        set +e
        "$manager" check-update > "$updates_file" 2>&1
        update_status=$?
        set -e
        if ((update_status != 0 && update_status != 100)); then
            cat "$updates_file" >&2
            echo "error: $manager check-update failed with status $update_status" >&2
            exit "$update_status"
        fi
        if "$manager" updateinfo list --security > "$security_file" 2>&1; then
            :
        else
            echo "warning: $manager does not expose security advisory details" >&2
        fi
        while IFS= read -r entry; do
            [[ -n "$entry" ]] || continue
            [[ "$entry" =~ ^(Last|Obsoleting|[[:space:]]*$) ]] && continue
            package="${entry%%[[:space:]]*}"
            if grep -Fq "$package" "$security_file"; then
                marker="SECURITY"
            else
                marker="update"
            fi
            printf '  %-8s %s\n' "$marker" "$entry"
        done < "$updates_file"
        ;;
    apk)
        apk update
        apk version -l '<' > "$updates_file"
        while IFS= read -r entry; do
            [[ -n "$entry" ]] && printf '  %-8s %s\n' "update" "$entry"
        done < "$updates_file"
        echo "  Security advisories are not classified by apk."
        ;;
esac

if [[ ! -s "$updates_file" ]]; then
    echo "All installed packages are up to date."
else
    count=$(grep -cve '^[[:space:]]*$' "$updates_file" || true)
    printf '%s package update(s) available. No packages were installed.\n' "$count"
fi
