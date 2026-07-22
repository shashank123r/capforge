#!/usr/bin/env bash
# CapForge CLI Examples
#
# Demonstrates the full CapForge CLI workflow:
#   1. Generate keys
#   2. Create an ACM
#   3. Inspect the ACM
#   4. Verify the ACM
#   5. Check capabilities
#   6. Delegate scope
#   7. Validate
#
# Usage:
#   cd /path/to/capforge
#   bash examples/cli/run_cli_examples.sh

set -euo pipefail

echo "══════════════════════════════════════════════════════════════════════════"
echo "CapForge CLI — Full Workflow Example"
echo "══════════════════════════════════════════════════════════════════════════"
echo ""

# ── Step 1: Generate keys ──────────────────────────────────────────

echo "──────────────────────────────────────────────────────────────────────────"
echo "Step 1: Generate Ed25519 key pair"
echo "──────────────────────────────────────────────────────────────────────────"
WORKDIR=$(mktemp -d)
echo "  Working directory: ${WORKDIR}"

capforge keygen --output "${WORKDIR}/agent-key"
echo ""
echo "  📁 Private key: ${WORKDIR}/agent-key.pem"
echo "  📁 Public key:  ${WORKDIR}/agent-key.pub"
echo ""

# ── Step 2: Create ACM ─────────────────────────────────────────────

echo "──────────────────────────────────────────────────────────────────────────"
echo "Step 2: Create and sign an ACM document"
echo "──────────────────────────────────────────────────────────────────────────"
capforge create \
  --spiffe-id "spiffe://acme-corp.com/agent/support-bot" \
  --sponsor "alice@acme-corp.com" \
  --capability knowledge_base:read \
  --capability knowledge_base:write \
  --capability tickets:read \
  --capability tickets:write \
  --constraint max_cost_per_session=0.05 \
  --constraint disallowed_tools=delete_user \
  --model "gpt-5" \
  --provider "openai" \
  --key-file "${WORKDIR}/agent-key.pem" \
  --output "${WORKDIR}/manifest.json"

echo ""
echo "  📁 Saved to: ${WORKDIR}/manifest.json"
echo ""

# ── Step 3: Inspect ACM ────────────────────────────────────────────

echo "──────────────────────────────────────────────────────────────────────────"
echo "Step 3: Inspect the ACM document"
echo "──────────────────────────────────────────────────────────────────────────"
capforge info "${WORKDIR}/manifest.json"
echo ""

# ── Step 4: Verify ACM ─────────────────────────────────────────────

echo "──────────────────────────────────────────────────────────────────────────"
echo "Step 4: Verify the ACM document"
echo "──────────────────────────────────────────────────────────────────────────"
capforge verify "${WORKDIR}/manifest.json" --trusted-roots "${WORKDIR}/agent-key.pub"
echo ""

# ── Step 5: Validate (temporal only) ───────────────────────────────

echo "──────────────────────────────────────────────────────────────────────────"
echo "Step 5: Validate ACM (temporal + structural, no crypto)"
echo "──────────────────────────────────────────────────────────────────────────"
capforge validate "${WORKDIR}/manifest.json"
echo ""

# ── Step 6: Delegate scope ─────────────────────────────────────────

echo "──────────────────────────────────────────────────────────────────────────"
echo "Step 6: Delegate scope to a sub-agent"
echo "──────────────────────────────────────────────────────────────────────────"
capforge delegate \
  --parent "${WORKDIR}/manifest.json" \
  --child-spiffe-id "spiffe://acme-corp.com/agent/search-worker" \
  --capability knowledge_base:read \
  --key-file "${WORKDIR}/agent-key.pem" \
  --output "${WORKDIR}/delegated.json"

echo ""
echo "  📁 Delegated ACM: ${WORKDIR}/delegated.json"
echo ""

capforge info "${WORKDIR}/delegated.json"

# ── Step 7: Python SDK check ───────────────────────────────────────

echo ""
echo "──────────────────────────────────────────────────────────────────────────"
echo "Step 7: Python SDK — runtime authorization check"
echo "──────────────────────────────────────────────────────────────────────────"
python3 -c "
from capforge import ACM

manifest = ACM.load('${WORKDIR}/manifest.json')

# Check authorized capability
result = manifest.check(resource='knowledge_base', action='read')
print(f'  ✅ knowledge_base:read  → allowed={result.allowed}')

# Check unauthorized capability
result = manifest.check(resource='knowledge_base', action='delete')
print(f'  ❌ knowledge_base:delete → allowed={result.allowed}  (reason: {result.reason})')

# Check with unauthorized model
result = manifest.check(resource='knowledge_base', action='read', model='llama-3')
print(f'  ❌ knowledge_base:read with llama-3 → allowed={result.allowed}  (reason: {result.reason})')
"
echo ""

# ── Summary ────────────────────────────────────────────────────────

echo "══════════════════════════════════════════════════════════════════════════"
echo "CLI Workflow Complete ✅"
echo "══════════════════════════════════════════════════════════════════════════"
echo ""
echo "  Files created:"
echo "    🔑 ${WORKDIR}/agent-key.pem"
echo "    🔑 ${WORKDIR}/agent-key.pub"
echo "    📜 ${WORKDIR}/manifest.json"
echo "    📜 ${WORKDIR}/delegated.json"
echo ""
echo "  Steps completed:"
echo "    1. ✅ Key generation"
echo "    2. ✅ ACM creation with signing"
echo "    3. ✅ ACM inspection"
echo "    4. ✅ ACM verification (temporal + crypto)"
echo "    5. ✅ ACM validation (temporal + structural)"
echo "    6. ✅ Delegation with scope narrowing"
echo "    7. ✅ Python SDK runtime authorization check"
echo ""

# Cleanup
rm -rf "${WORKDIR}"
