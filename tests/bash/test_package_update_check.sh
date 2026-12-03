#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT="$ROOT/bash/admin/package-update-check.sh"
TEMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TEMP_DIR"' EXIT
mkdir "$TEMP_DIR/bin"

cat > "$TEMP_DIR/bin/apt-get" <<'EOF'
#!/usr/bin/env bash
[[ "$1" == update ]] || exit 2
echo "index refreshed"
EOF
cat > "$TEMP_DIR/bin/apt" <<'EOF'
#!/usr/bin/env bash
cat <<'OUTPUT'
Listing...
openssl/oldstable-security 3.0.0 amd64 [upgradable from: 2.9.0]
curl/oldstable 8.0.0 amd64 [upgradable from: 7.9.0]
OUTPUT
EOF
cat > "$TEMP_DIR/bin/apt-cache" <<'EOF'
#!/usr/bin/env bash
if [[ "$2" == openssl ]]; then
    echo " 500 https://security.example/ stable-security/main amd64 Packages"
fi
EOF
chmod +x "$TEMP_DIR/bin/"*

output="$(PATH="$TEMP_DIR/bin:$PATH" bash "$SCRIPT")"
[[ "$output" == *"SECURITY"* ]] || { echo "FAIL: security update not flagged" >&2; exit 1; }
[[ "$output" == *"openssl/oldstable-security"* ]] || { echo "FAIL: package not listed" >&2; exit 1; }
[[ "$output" == *"curl/oldstable"* ]] || { echo "FAIL: ordinary update not listed" >&2; exit 1; }
[[ "$output" == *"No packages were installed."* ]] || { echo "FAIL: report missing summary" >&2; exit 1; }

if bash "$SCRIPT" unexpected >/dev/null 2>&1; then
    echo "FAIL: unexpected arguments should fail" >&2
    exit 1
fi

echo "PASS: package-update-check.sh"
