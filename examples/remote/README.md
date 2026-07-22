# Remote Policy Distribution Examples

Demonstrates how to fetch, cache, and verify ACM manifests from remote HTTP servers.

## Overview

CapForge supports centrally managed capability manifests. Applications automatically
retrieve, cache, refresh, and validate manifests over HTTP — no local JSON parsing
required.

```
┌──────────────────┐       HTTP GET        ┌──────────────────┐
│   AI Agent       │  ──────────────────►  │   Policy Server  │
│                  │                       │                  │
│  ACM.fetch(url)  │  ◄──────────────────  │  ACM Document    │
│                  │     ETag + Signature  │  (signed JSON)   │
│  ┌────────────┐  │                       └──────────────────┘
│  │ Cache      │  │
│  │ ETag       │  │       ┌──────────────┐
│  │ Offline    │  │       │  Signature   │
│  └────────────┘  │       │  Verification│
│                  │       └──────────────┘
└──────────────────┘
```

## Examples

| Example | Description |
|:--------|:------------|
| `server.py` | Simple ACM policy server using `http.server` |
| `client.py` | Client that fetches and uses an ACM from the server |
| `demo.sh` | Automated demo that starts server, runs client, shows output |

## Usage

```bash
# Start the policy server
python examples/remote/server.py &
sleep 1

# Fetch and use the ACM
python examples/remote/client.py

# Or run the full demo
bash examples/remote/demo.sh
```

## API

```python
from capforge import ACM

# Fetch a remote manifest with signature verification
manifest = ACM.fetch(
    "https://policy.company.com/acm/agent-42",
    trusted_keys=["root.pub"],
)

# Use it like any local ACM
result = manifest.check(resource="email", action="send")

# Refresh from the server
manifest.refresh()

# Invalidate cache (re-fetches on next check)
manifest.invalidate()
```

## Security

- Every downloaded ACM must pass signature verification
- Expiration validation is always enforced
- Delegation chain validation is maintained
- Offline cache never serves expired manifests
- ETag/Last-Modified prevent replay attacks

## See Also

- [CapForge README](../../README.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
