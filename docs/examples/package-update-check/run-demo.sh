#!/usr/bin/env bash
set -Eeuo pipefail

HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$HERE/../../.." && pwd)"
SCRIPT="$ROOT/bash/admin/package-update-check.sh"
TEMP_DIR="$(mktemp -d)"
trap 'rm -rf -- "$TEMP_DIR"' EXIT

mkdir -p "$TEMP_DIR/bin"
cat > "$TEMP_DIR/bin/apt-get" <<'EOF'
#!/usr/bin/env bash
[[ "${1:-}" == update ]] || exit 2
echo "Demo package index refreshed."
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
if [[ "${2:-}" == openssl ]]; then
    echo " 500 https://security.example.invalid/ stable-security/main amd64 Packages"
fi
EOF
chmod +x "$TEMP_DIR/bin/"*

PATH="$TEMP_DIR/bin:$PATH" bash "$SCRIPT"
