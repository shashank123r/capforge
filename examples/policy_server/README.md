# CapForge Policy Server

A centralized REST API server for managing Agent Capability Manifests (ACMs).
Supports CRUD, signing, key rotation, revocation, versioning, audit logging,
and Prometheus metrics — all using the CapForge SDK under the hood.

## Quick Start

```bash
# Install dependencies
pip install capforge-server

# Start the server
python examples/policy_server/server.py
```

The server starts on `http://0.0.0.0:8000` with API docs at `http://localhost:8000/docs`.

## Authentication

Set a bearer token via environment variable:

```bash
export CAPFORGE_BEARER_TOKEN=my-secret-token
python examples/policy_server/server.py
```

Include the token in API requests:

```bash
curl -H "Authorization: Bearer my-secret-token" http://localhost:8000/health
```

## Running the Demo Client

With the server running, execute the client to see all API features:

```bash
python examples/policy_server/client.py
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Server info |
| `GET` | `/health` | Health check |
| `GET` | `/metrics` | Prometheus metrics |
| `POST` | `/acm` | Create ACM |
| `GET` | `/acm` | List ACMs |
| `GET` | `/acm/{id}` | Get ACM |
| `PUT` | `/acm/{id}` | Update ACM |
| `DELETE` | `/acm/{id}` | Delete ACM |
| `POST` | `/acm/{id}/sign` | Sign ACM |
| `POST` | `/acm/{id}/revoke` | Revoke ACM |
| `GET` | `/acm/{id}/versions` | Version history |
| `GET` | `/keys` | List signing keys |
| `POST` | `/keys/rotate` | Rotate keys |
| `GET` | `/audit` | Audit log |

## Docker

```bash
docker-compose -f examples/policy_server/docker-compose.yml up
```

## Architecture

```
┌──────────────┐     ┌──────────────────────────────────────┐
│   Client     │     │          Policy Server               │
│  (any HTTP)  │────▶│                                      │
└──────────────┘     │  FastAPI ──▶ Routes ──▶ Storage     │
                     │                        │             │
                     │  Auth ──▶ Signing ─────┘             │
                     │                        │             │
                     │              SQLite/PostgreSQL       │
                     └──────────────────────────────────────┘
```
