# CapForge × FastAPI

**ACM-protected FastAPI endpoints** — validates ACM authorization tokens before allowing API access.

```
pip install capforge fastapi uvicorn
python examples/fastapi/acm_protected_api.py
```

---

## Architecture

```
Client Request
    │
    ▼
┌───────────────────────────────────────────────┐
│              FastAPI Application              │
│                                               │
│  ┌─────────────────────────────────────────┐  │
│  │        GET /agents/{id}                 │  │
│  │        POST /agents/{id}/execute        │  │
│  └─────────────────────────────────────────┘  │
│                     │                         │
│                     ▼                         │
│  ┌─────────────────────────────────────────┐  │
│  │      ACM Dependencies                   │  │
│  │                                         │  │
│  │  get_acm_from_header()                  │  │
│  │    ├─ Parse X-ACM-Token from header     │  │
│  │    ├─ ACM.load(token)                   │  │
│  │    ├─ acm.verify()                      │  │
│  │    └─ return acm                        │  │
│  │                                         │  │
│  │  require_capability(resource, action)   │  │
│  │    ├─ acm.check(resource, action)       │  │
│  │    ├─ [if denied] → 403 Forbidden       │  │
│  │    └─ [if allowed] → return acm         │  │
│  └─────────────────────────────────────────┘  │
└───────────────────────────────────────────────┘
```

---

## What It Demonstrates

| Endpoint | Auth Required | Behavior |
|:---------|:--------------|:---------|
| `GET /agents/{id}` | Valid ACM + `agent:read` capability | ✅ Returns agent info |
| `POST /agents/{id}/execute` | Valid ACM + `agent:execute` capability | ✅ Executes action |
| Any endpoint | Missing/expired ACM | ❌ 403 Forbidden |
| Any endpoint | Valid ACM but wrong capability | ❌ 403 Forbidden |

---

## API

### Request

```bash
# Authorized request
curl -X POST http://localhost:8000/agents/support-bot/execute \
  -H "X-ACM-Token: $(cat signed_manifest.json | base64)" \
  -H "Content-Type: application/json" \
  -d '{"action": "search_kb", "params": {"query": "ACM protocol"}}'

# Unauthorized request (missing capability)
curl -X POST http://localhost:8000/agents/support-bot/execute \
  -H "X-ACM-Token: $(cat signed_manifest.json | base64)" \
  -H "Content-Type: application/json" \
  -d '{"action": "delete_user", "params": {"user_id": "123"}}'
```

### Response

```json
// 200 — Authorized
{
  "status": "executed",
  "agent_id": "support-bot",
  "action": "search_kb",
  "result": "Knowledge base results for: ACM protocol"
}

// 403 — Forbidden
{
  "detail": "ACM denied: Capability 'agent:delete' is not authorized"
}
```

---

## Quick Start

```bash
# Install dependencies
pip install capforge fastapi uvicorn

# Run the API server
python examples/fastapi/acm_protected_api.py
# → Server running at http://localhost:8000
# → API docs at http://localhost:8000/docs

# In another terminal, test with curl
curl http://localhost:8000/agents/support-bot
# → {"agent_id":"support-bot","status":"active","required_capability":"agent:read"}
```

---

## Key Files

| File | Purpose |
|:-----|:--------|
| `acm_protected_api.py` | FastAPI application with ACM dependencies |

---

## Related Documentation

- [CapForge ARCHITECTURE.md](../../ARCHITECTURE.md)
- [CapForge SPECIFICATION.md](../../SPECIFICATION.md)
