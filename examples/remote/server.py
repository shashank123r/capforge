#!/usr/bin/env python3
"""Simple ACM policy server.

Serves signed ACM manifests over HTTP, with ETag support for
conditional requests.

Usage:
    python examples/remote/server.py
"""

from __future__ import annotations

import json
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM, Capability, Constraints
from capforge._crypto import generate_private_key, write_key_pair

# ── Generate a signed ACM manifest ───────────────────────────────

HOST = "localhost"
PORT = 8080
MANIFEST_PATH = Path(__file__).parent / "manifest.json"
KEY_PATH = Path(__file__).parent / "policy_server"


def generate_manifest() -> ACM:
    """Create and sign a fresh ACM manifest."""
    key = generate_private_key()

    acm = ACM.create(
        spiffe_id="spiffe://capforge.org/agent/remote-bot",
        sponsor="policy@company.com",
        capabilities=[
            Capability(resource="email", action="send"),
            Capability(resource="database", action="read"),
            Capability(resource="weather", action="read"),
        ],
        constraints=Constraints(
            max_cost_per_session=0.50,
            max_tokens_per_session=100000,
        ),
        ttl=86400,  # 24 hours
        model="gpt-5",
        provider="openai",
    )
    acm.sign(key)

    # Save the public key for clients
    write_key_pair(key, path_prefix=str(KEY_PATH))

    return acm


manifest = generate_manifest()
manifest_json = manifest.to_json()
manifest_bytes = manifest_json.encode("utf-8")
manifest_etag = f'"{hash(manifest_json)}"'


# ── HTTP Handler ─────────────────────────────────────────────────


class ACMRequestHandler(SimpleHTTPRequestHandler):
    """Serves the ACM manifest with ETag support."""

    def do_GET(self) -> None:
        if self.path == "/acm/agent-42":
            self._serve_manifest()
        else:
            self.send_error(404, "Not found")

    def _serve_manifest(self) -> None:
        # Check conditional headers
        client_etag = self.headers.get("If-None-Match")
        if client_etag == manifest_etag:
            self.send_response(304)
            self.end_headers()
            return

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("ETag", manifest_etag)
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(manifest_bytes)


# ── Main ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), ACMRequestHandler)
    print(f"ACM Policy Server running on http://{HOST}:{PORT}")
    print(f"  Endpoint: http://{HOST}:{PORT}/acm/agent-42")
    print(f"  Agent:    {manifest.spiffe_id}")
    print(f"  Sponsor:  {manifest.sponsor}")
    print(f"  Expires:  {manifest.expires_at}")
    print(f"  ETag:     {manifest_etag}")
    print(f"  Public key: {KEY_PATH}.pub")
    print()
    print("Press Ctrl+C to stop.")
    print("-" * 50)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()
