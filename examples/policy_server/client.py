#!/usr/bin/env python3
"""CapForge Policy Server — example client.

Demonstrates all API interactions against a running policy server.

Usage::

    # Start the server first:
    python examples/policy_server/server.py &

    # Then run the client:
    python examples/policy_server/client.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import httpx

# Ensure the SDK is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

# ── Configuration ─────────────────────────────────────────────────

BASE_URL = "http://localhost:8000"
BEARER_TOKEN = "dev-token-123"
HEADERS = {
    "Authorization": f"Bearer {BEARER_TOKEN}",
    "Content-Type": "application/json",
}

# ── Sample Manifest ───────────────────────────────────────────────

SAMPLE_MANIFEST: dict[str, Any] = {
    "acm_version": "0.1.0",
    "agent": {
        "spiffe_id": "spiffe://acme.org/agent/deploy-bot",
        "model": "gpt-5",
        "provider": "openai",
    },
    "human_sponsor": "dev@acme.org",
    "issuer": "spiffe://acme.org/policy-server",
    "capabilities": [
        {"resource": "email", "action": "send", "constraints": {"max_recipients": 10}},
        {"resource": "database", "action": "read"},
        {"resource": "github", "action": "search"},
    ],
    "expires_at": "2030-12-31T23:59:59Z",
    "not_before": "2024-01-01T00:00:00Z",
}


# ── Helpers ───────────────────────────────────────────────────────


def print_response(label: str, response: httpx.Response) -> None:
    """Pretty-print an API response."""
    status = response.status_code
    emoji = "✅" if 200 <= status < 300 else "❌" if 400 <= status < 500 else "⚠️"
    print(f"\n  {emoji} {label} [{status}]")
    try:
        data = response.json()
        print(f"     {json.dumps(data, indent=4)[:600]}")
    except Exception:
        print(f"     {response.text[:200]}")


# ── Demo ──────────────────────────────────────────────────────────


def main() -> None:
    """Run the policy server client demo."""
    print("=" * 60)
    print("  CapForge Policy Server — Client Demo")
    print("=" * 60)

    client = httpx.Client(base_url=BASE_URL, headers=HEADERS, timeout=10)

    # 1. Health check
    print("\n" + "─" * 60)
    print("  Step 1: Health Check")
    response = client.get("/health")
    print_response("GET /health", response)

    # 2. Root
    print("\n" + "─" * 60)
    print("  Step 2: Root Info")
    response = client.get("/")
    print_response("GET /", response)

    # 3. List keys
    print("\n" + "─" * 60)
    print("  Step 3: List Signing Keys")
    response = client.get("/keys")
    print_response("GET /keys", response)

    # 4. Create ACM
    print("\n" + "─" * 60)
    print("  Step 4: Create ACM Manifest")
    agent_id = "spiffe://acme.org/agent/deploy-bot"
    response = client.post(
        "/acm",
        json={"agent_spiffe_id": agent_id, "manifest": SAMPLE_MANIFEST},
    )
    print_response("POST /acm", response)

    # 5. Get ACM
    print("\n" + "─" * 60)
    print("  Step 5: Get ACM Manifest")
    response = client.get(f"/acm/{agent_id}")
    print_response(f"GET /acm/{agent_id}", response)

    # 6. Sign ACM
    print("\n" + "─" * 60)
    print("  Step 6: Sign ACM Manifest")
    response = client.post(f"/acm/{agent_id}/sign")
    print_response(f"POST /acm/{agent_id}/sign", response)

    # 7. Verify signed (get again)
    print("\n" + "─" * 60)
    print("  Step 7: Verify Signed Manifest")
    response = client.get(f"/acm/{agent_id}")
    data = response.json()
    if data.get("signature"):
        print(f"     ✅ Signature present: {data['signature'][:40]}...")
        print(f"     ✅ Key ID: {data['kid']}")
    else:
        print("     ❌ No signature found!")

    # 8. Update ACM
    print("\n" + "─" * 60)
    print("  Step 8: Update ACM Manifest")
    updated_manifest = dict(SAMPLE_MANIFEST)
    updated_manifest["human_sponsor"] = "new-sponsor@acme.org"
    response = client.put(
        f"/acm/{agent_id}",
        json={"manifest": updated_manifest},
    )
    print_response(f"PUT /acm/{agent_id}", response)
    print(f"     → New version: {response.json()['version']}")

    # 9. Get versions
    print("\n" + "─" * 60)
    print("  Step 9: Get Version History")
    response = client.get(f"/acm/{agent_id}/versions")
    print_response(f"GET /acm/{agent_id}/versions", response)
    versions = response.json()
    print(f"     → {len(versions)} versions found")

    # 10. Search ACMs
    print("\n" + "─" * 60)
    print("  Step 10: Search ACMs")
    response = client.get("/acm?search=deploy")
    print_response("GET /acm?search=deploy", response)

    # 11. List ACMs
    print("\n" + "─" * 60)
    print("  Step 11: List All ACMs")
    response = client.get("/acm")
    print_response("GET /acm", response)

    # 12. Revoke ACM
    print("\n" + "─" * 60)
    print("  Step 12: Revoke ACM")
    response = client.post(f"/acm/{agent_id}/revoke")
    print_response(f"POST /acm/{agent_id}/revoke", response)

    # 13. Rotate Keys
    print("\n" + "─" * 60)
    print("  Step 13: Rotate Signing Keys")
    response = client.post("/keys/rotate")
    print_response("POST /keys/rotate", response)

    # 14. Metrics
    print("\n" + "─" * 60)
    print("  Step 14: Metrics")
    response = client.get("/metrics")
    print(f"\n  ✅ GET /metrics [{response.status_code}]")
    for line in response.text.strip().split("\n"):
        if not line.startswith("#"):
            print(f"     {line}")

    # 15. Audit Log
    print("\n" + "─" * 60)
    print("  Step 15: Audit Log")
    response = client.get("/audit")
    print_response("GET /audit", response)
    entries = response.json()
    print(f"     → {len(entries)} audit entries")
    for entry in entries[:5]:
        print(f"       • {entry['action']} — {entry.get('actor', '?')}")

    # 16. Delete ACM
    print("\n" + "─" * 60)
    print("  Step 16: Delete ACM")
    response = client.delete(f"/acm/{agent_id}")
    print_response(f"DELETE /acm/{agent_id}", response)

    # Summary
    print("\n" + "=" * 60)
    print("  Demo Complete!")
    print("  All API endpoints demonstrated successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()
