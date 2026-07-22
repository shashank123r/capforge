#!/usr/bin/env python3
"""Client that fetches an ACM manifest from a remote policy server.

Usage:
    python examples/remote/client.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM
from capforge_remote import RemoteClient

# Server URL
SERVER_URL = "http://localhost:8080/acm/agent-42"
KEY_PATH = Path(__file__).parent / "policy_server.pub"
KEY_PATH_STR = str(KEY_PATH)


def main() -> None:
    """Fetch and use a remote ACM manifest."""
    print("=" * 60)
    print("CapForge Remote Policy Distribution — Client Demo")
    print("=" * 60)

    # Create a RemoteClient with the server's public key
    client = RemoteClient(trusted_keys=[KEY_PATH_STR])

    # ── Fetch the manifest ───────────────────────────────────────
    print("\n[1] Fetching manifest...")
    print(f"    URL: {SERVER_URL}")
    manifest = client.fetch(SERVER_URL)

    print(f"    Agent:      {manifest.spiffe_id}")
    print(f"    Sponsor:    {manifest.sponsor}")
    print(f"    Capabilities: {len(manifest.capabilities_list)}")
    print(f"    Signed:     {'yes' if manifest.signature else 'no'}")

    # ── Use the manifest ─────────────────────────────────────────
    print("\n[2] Authorizing actions...")

    # Allowed
    result = manifest.check(resource="email", action="send")
    print(f"    email:send      → {'ALLOWED' if result.allowed else 'DENIED'}")

    result = manifest.check(resource="database", action="read")
    print(f"    database:read   → {'ALLOWED' if result.allowed else 'DENIED'}")

    # Denied
    result = manifest.check(resource="admin", action="shutdown")
    print(f"    admin:shutdown  → {'ALLOWED' if result.allowed else 'DENIED'}")

    # ── Cache demonstration ──────────────────────────────────────
    print("\n[3] Cache demonstration...")
    print("    Fetching again (should use cache)...")

    import time
    start = time.perf_counter()
    cached = client.fetch(SERVER_URL)
    elapsed = (time.perf_counter() - start) * 1000
    print(f"    Cached fetch: {elapsed:.2f}ms")
    assert cached.spiffe_id == manifest.spiffe_id

    print("\n" + "=" * 60)
    print("Demo completed successfully.")
    print("=" * 60)


if __name__ == "__main__":
    main()
