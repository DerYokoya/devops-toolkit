#!/usr/bin/env bash
# Builds demo-data/, a self-contained sandbox with sample files for the demo.
# Safe to re-run: demo-data/ is deleted and recreated each time.
set -Eeuo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$HERE/.." && pwd)"
DEMO_DIR="$ROOT/demo-data"

# demo-data/ contains throwaway git repos; give them an identity without
# requiring the user to configure git globally.
export GIT_AUTHOR_NAME="Demo User"
export GIT_AUTHOR_EMAIL="demo@example.com"
export GIT_COMMITTER_NAME="Demo User"
export GIT_COMMITTER_EMAIL="demo@example.com"

rm -rf -- "$DEMO_DIR"
mkdir -p \
    "$DEMO_DIR/messy-files/photos" \
    "$DEMO_DIR/messy-files/docs" \
    "$DEMO_DIR/data" \
    "$DEMO_DIR/logs" \
    "$DEMO_DIR/project/src" \
    "$DEMO_DIR/backups"

# --- messy-files: fodder for organize_files.py and duplicate_finder.py ------
printf 'quarterly report contents\n' > "$DEMO_DIR/messy-files/report.pdf.txt"
printf 'fake pdf bytes\n'            > "$DEMO_DIR/messy-files/docs/report.pdf"
printf 'fake pdf bytes\n'            > "$DEMO_DIR/messy-files/docs/report-copy.pdf"
printf 'holiday photo placeholder\n' > "$DEMO_DIR/messy-files/photos/beach.jpg"
printf 'holiday photo placeholder\n' > "$DEMO_DIR/messy-files/photos/beach-copy.jpg"
printf 'meeting notes\n'              > "$DEMO_DIR/messy-files/notes.txt"
printf 'meeting notes\n'              > "$DEMO_DIR/messy-files/notes-backup.txt"
printf 'ID3 fake audio\n'             > "$DEMO_DIR/messy-files/song.mp3"
printf 'random data\n'               > "$DEMO_DIR/messy-files/random.bin"

# --- data: messy CSV for csv_cleaner.py --------------------------------------
cat > "$DEMO_DIR/data/contacts.csv" <<'EOF'
id,name,email,signup_date,city
1,Ada Lovelace,ada@example.com,2024-01-15,London
2,Grace Hopper,grace@example.com,15/03/2024,New York
3,Alan Turing,alan@example.com,,London
2,Grace Hopper,grace@example.com,2024-03-15,New York
4,Katherine Johnson,katherine@example.com,not-a-date,Virginia
5,Edsger Dijkstra,edsger@example.com,2024-06-01,Utrecht
EOF

# --- logs --------------------------------------------------------------------
cp "$ROOT/tests/python/fixtures/app-sample.log" "$DEMO_DIR/logs/app.log"

cat > "$DEMO_DIR/logs/auth.log" <<'EOF'
Jan 05 09:12:01 web01 sshd[101]: Failed password for root from 203.0.113.7 port 51234 ssh2
Jan 05 09:12:05 web01 sshd[102]: Failed password for invalid user admin from 203.0.113.7 port 51235 ssh2
Jan 05 09:12:09 web01 sshd[103]: Failed password for root from 203.0.113.7 port 51236 ssh2
Jan 05 09:13:00 web01 sshd[104]: Failed password for root from 198.51.100.23 port 44001 ssh2
Jan 05 09:13:02 web01 sshd[105]: Failed password for invalid user test from 198.51.100.23 port 44002 ssh2
Jan 05 09:14:10 web01 sshd[106]: Accepted password for deploy from 192.0.2.5 port 22 ssh2
EOF

# old logs for log-rotate.sh (mtime controls age; must sit directly in logs/)
for i in 1 2 3; do
    printf 'old log line %d\n' "$i" > "$DEMO_DIR/logs/app-old-$i.log"
    touch -d "$((i * 5)) days ago" "$DEMO_DIR/logs/app-old-$i.log"
done

# --- urls.txt for health_check.py / ssl_expiry_check.py ----------------------
cat > "$DEMO_DIR/urls.txt" <<'EOF'
https://example.com
https://github.com
http://127.0.0.1:9
EOF

# ssl_expiry_check.py only accepts https:// URLs
cat > "$DEMO_DIR/urls-https.txt" <<'EOF'
https://example.com
https://github.com
EOF

# --- project: small app for backup.sh and deploy.sh dry-run ------------------
cat > "$DEMO_DIR/project/README.md" <<'EOF'
# Demo Project

A tiny app used to demonstrate devops-toolkit scripts.
EOF
cat > "$DEMO_DIR/project/src/app.py" <<'EOF'
def main():
    print("hello from the demo project")


if __name__ == "__main__":
    main()
EOF
cat > "$DEMO_DIR/project/requirements.txt" <<'EOF'
# no third-party dependencies
EOF
cd "$DEMO_DIR/project" && git init -q && git add -A \
    && git -c user.name=demo -c user.email=demo@example.com commit -qm "initial" \
    && cd "$ROOT"

# --- users.txt for provision-users.sh (dry run only) -------------------------
cat > "$DEMO_DIR/users.txt" <<'EOF'
# demo user list - public keys only
alice   ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAliceAliceAliceAliceAliceAliceAliceAlice alice@laptop
bob     ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQBobBobBobBobBobBobBobBobBobBob bob@desktop
carol
EOF

# --- stale git repo for stale-branch-cleaner.sh -------------------------------
STALE="$DEMO_DIR/stale-repo"
mkdir -p "$STALE"
cd "$STALE"
git init -qb main
git -c user.name=demo -c user.email=demo@example.com commit -qm init --allow-empty

# merged branch: has commits, all reachable from main
git checkout -qb feature/merged
git -c user.name=demo -c user.email=demo@example.com commit -qm "merged work" --allow-empty
git checkout -q main
git merge -q --no-ff feature/merged -m "merge feature/merged"

# stale unmerged branch: last commit ~400 days ago
git checkout -qb feature/stale
GIT_COMMITTER_DATE="2025-11-14T00:00:00Z" GIT_AUTHOR_DATE="2025-11-14T00:00:00Z" \
    git -c user.name=demo -c user.email=demo@example.com commit -qm "old unmerged work" --allow-empty
git checkout -q main
cd "$ROOT"

echo "Demo data ready in $DEMO_DIR"
echo "Next: follow demo/DEMO.md scene by scene."
