#!/usr/bin/env bash
# ────────────────────────────────────────────────────────────────
# CapForge Remote Policy Distribution — Demo Script
# ────────────────────────────────────────────────────────────────
# This script starts a policy server, runs the client, and
# demonstrates remote ACM manifest fetching with caching.
#
# Usage:
#   bash examples/remote/demo.sh
#
# Prerequisites:
#   pip install capforge capforge-remote
# ────────────────────────────────────────────────────────────────

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

echo "═══════════════════════════════════════════════════════════"
echo "  CapForge Remote Policy Distribution — Demo"
echo "═══════════════════════════════════════════════════════════"
echo ""

# Step into project root
cd "$PROJECT_DIR"

# Clean up any previous state
echo "[1/5] Cleaning up previous state..."
rm -f "$SCRIPT_DIR/policy_server.pem" "$SCRIPT_DIR/policy_server.pub" 2>/dev/null || true
echo "  ✓ Clean"
echo ""

# Start the policy server in the background
echo "[2/5] Starting ACM Policy Server..."
python "$SCRIPT_DIR/server.py" &
SERVER_PID=$!
echo "  ✓ Server started (PID: $SERVER_PID)"
echo ""

# Wait for the server to be ready
echo "[3/5] Waiting for server..."
sleep 2
echo "  ✓ Server ready"
echo ""

# Run the client
echo "[4/5] Running client..."
python "$SCRIPT_DIR/client.py" 2>&1
echo "  ✓ Client completed"
echo ""

# Cleanup
echo "[5/5] Stopping server..."
kill $SERVER_PID 2>/dev/null || true
wait $SERVER_PID 2>/dev/null || true
echo "  ✓ Server stopped"
echo ""

echo "═══════════════════════════════════════════════════════════"
echo "  Demo completed successfully."
echo "═══════════════════════════════════════════════════════════"
