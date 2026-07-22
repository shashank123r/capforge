#!/usr/bin/env bash
# CapForge Policy Server — Automated Demo
# Start the server, run the client, then clean up.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
DB_FILE="/tmp/capforge_demo.db"
PID_FILE="/tmp/capforge_server.pid"

echo "╔══════════════════════════════════════════════════╗"
echo "║   CapForge Policy Server — Automated Demo       ║"
echo "╚══════════════════════════════════════════════════╝"

# Cleanup handler
cleanup() {
    echo ""
    echo "Cleaning up..."
    if [ -f "$PID_FILE" ]; then
        kill "$(cat "$PID_FILE")" 2>/dev/null || true
        rm -f "$PID_FILE"
    fi
    rm -f "$DB_FILE"
    echo "Done."
}
trap cleanup EXIT

# Start server
echo ""
echo "Starting Policy Server..."
CAPFORGE_DATABASE_URL="sqlite:///${DB_FILE}" \
CAPFORGE_BEARER_TOKEN="demo-token" \
python "$SCRIPT_DIR/server.py" &
SERVER_PID=$!
echo "$SERVER_PID" > "$PID_FILE"

# Wait for server to start
echo "Waiting for server..."
for i in $(seq 1 30); do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "Server is ready! (attempt $i)"
        break
    fi
    sleep 1
done

# Run client
echo ""
echo "Running client demo..."
python "$SCRIPT_DIR/client.py"

echo ""
echo "Demo finished successfully!"
