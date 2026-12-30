<div align="center">

# CapForge

**Policy-as-Code for AI agents — signed capability manifests with runtime authorization.**

[![PyPI](https://img.shields.io/pypi/v/capforge)](https://pypi.org/project/capforge/)
[![Python](https://img.shields.io/pypi/pyversions/capforge)](https://pypi.org/project/capforge/)
[![License](https://img.shields.io/pypi/l/capforge)](LICENSE)
[![CI](https://img.shields.io/github/actions/workflow/status/shashank123r/capforge/ci.yml?branch=main)](.github/workflows/ci.yml)
[![Ruff](https://img.shields.io/badge/code_style-Ruff-000000)](pyproject.toml)
[![Mypy](https://img.shields.io/badge/type_checker-mypy--strict-blue)](pyproject.toml)

**`pip install capforge`** · Python 3.12+ · Apache 2.0

</div>

## Demo

[![Deployment permissions](assets/CapForge.gif)](assets/CapForge.mp4)

A release agent can deploy to staging, but CapForge denies the same request in production.

[Watch the 20-second demo with sound](assets/CapForge.mp4)

---

## Quick Start (30 seconds)

```bash
pip install capforge capforge-mcp
```

```python
from capforge import ACM, Capability
from capforge_mcp import ACMProtectedMCP

# 1. Create a signed permission slip for your agent
manifest = ACM.create(
    spiffe_id="spiffe://org/agent/bot",
    sponsor="dev@org.com",
    capabilities=[Capability(resource="email", action="send")],
)

# 2. Protect an MCP server
mcp = ACMProtectedMCP("Bot", acm=manifest)

@mcp.tool(resource="email", action="send")
def send_email(to: str, body: str) -> str:
    return f"Sent to {to}: {body}"

# 3. Run — every tool call passes through ACM.check() automatically
mcp.run(transport="stdio")
```

---

## The Problem

MCP defines **how** tools are exposed. It does not define **who** is allowed to invoke them.

Without CapForge, every tool executes immediately — the agent's identity, permissions, and limits are never verified at runtime.

```
LLM
│
▼
MCP Client
│
▼
Tool (no authorization)
```

CapForge inserts a cryptographically verifiable check before every invocation:

```
LLM
│
▼
MCP Client
│
▼
CapForge
│
├─ ACM.check() ──► Tool (authorized)
│       │
│       ▼
│  Deny + structured error
```

*Without CapForge, any client can invoke any tool. With CapForge, every invocation is authorized.*

---

## Features

| Capability | CapForge |
|:-----------|:---------|
| Runtime authorization | ✅ Every tool call verified before execution |
| Capability-based permissions | ✅ Resource:action pairs (e.g. `database:read`) |
| Budget limits | ✅ Cost, tokens, execution time per session |
| Model restrictions | ✅ Whitelist allowed models |
| Blocked tools | ✅ Deny specific tools by name |
| Manifest signing | ✅ Ed25519 cryptographic signatures |
| Delegation | ✅ Narrowed-scope sub-manifests |
| Remote policy distribution | ✅ Centralized ACM serving with caching |
| Audit logging | ✅ Structured events for every decision |
| Policy server | ✅ REST API for ACM management |
| No framework lock-in | ✅ Works with MCP, LangGraph, CrewAI, FastAPI, OpenAI Agents, any custom runtime |

---

## Installation

```bash
# Core SDK (required for all features)
pip install capforge

# MCP adapter (MCP server authorization)
pip install capforge-mcp
```

Only install what you need. The core SDK has **zero framework dependencies**.

---

## Walkthrough

### Create and sign a manifest

```bash
# Generate an Ed25519 signing key
capforge keygen --output ./my-key
```

```python
from capforge import ACM, Capability, Constraints

manifest = ACM.create(
    spiffe_id="spiffe://acme.org/agent/support-bot",
    sponsor="alice@acme.org",
    capabilities=[
        Capability(resource="knowledge_base", action="read"),
        Capability(resource="tickets", action="write"),
    ],
    constraints=Constraints(max_cost_per_session=0.05),
)
manifest.sign("./my-key.pem")   # signs with Ed25519 private key
manifest.save("manifest.json")
```

### Load, verify, and check at runtime

```python
loaded = ACM.load("manifest.json")
loaded.verify(trusted_keys=["my-key.pub"])

result = loaded.check(resource="knowledge_base", action="read")
if result.allowed:
    print(f"✅ Authorized — remaining budget: ${result.remaining_budget['cost']:.2f}")
else:
    print(f"❌ Denied: {result.reason}")
```

### Delegate scope to a sub-agent

```python
child = manifest.delegate(
    child_spiffe_id="spiffe://acme.org/agent/search-worker",
    capabilities=[Capability(resource="knowledge_base", action="read")],
    key="my-key.pem",
)
```

---

## CLI

```bash
capforge --help
```

| Command | Description |
|:--------|:------------|
| `keygen --output <prefix>` | Generate Ed25519 key pair (`.pem` + `.pub`) |
| `create` | Create and sign an ACM document |
| `verify <file> --trusted-roots <pubkey>` | Temporal + cryptographic verification |
| `validate <file>` | Temporal + structural validation (no crypto) |
| `info <file>` | Human-readable ACM inspection |
| `delegate` | Create a delegated ACM with narrowed scope |

```bash
capforge keygen --output ./my-key
capforge create \
  --spiffe-id spiffe://acme.org/agent/bot \
  --sponsor alice@acme.org \
  --capability knowledge_base:read \
  --capability tickets:write \
  --constraint max_cost_per_session=0.05 \
  --key-file ./my-key.pem \
  --output manifest.json
capforge verify manifest.json --trusted-roots ./my-key.pub
```

---

## Framework Integrations

| Framework | Package | How it works | Example |
|:----------|:--------|:-------------|:--------|
| **MCP** | `capforge-mcp` | Protect MCP tool execution — `ACMProtectedMCP` wraps every tool call | [`examples/mcp/`](examples/mcp/) |
| **LangGraph** | `capforge-langgraph` | Wrap LangChain tools — `ACMControlledTool` checks before `invoke()` | [`examples/langgraph/`](examples/langgraph/) |
| **CrewAI** | _(adapter)_ | `ACMControlledCrewTool` — ACM check before CrewAI tool execution | [`examples/crewai/`](examples/crewai/) |
| **FastAPI** | _(adapter)_ | `require_capability()` dependency — protect API endpoints with ACM | [`examples/fastapi/`](examples/fastapi/) |
| **OpenAI Agents** | _(adapter)_ | `ACMControlledFunctionTool` — ACM check before function calls | [`examples/openai_agents/`](examples/openai_agents/) |
| **Custom** | _(guide)_ | Call `manifest.check(resource, action)` before any tool execution | — |

📖 All examples: [`examples/`](examples/)

---

## Why CapForge?

| Without CapForge | With CapForge |
|:-----------------|:--------------|
| Tools execute immediately | ACM verifies permissions first |
| No agent identity verification | Cryptographically signed SPIFFE identity |
| Ad-hoc API key checks | Structured resource:action capabilities |
| No budget enforcement | Cost, token, and time limits per session |
| Unclear error on denial | Structured `PolicyDecision` with reason + constraint |
| No audit trail | Every decision logged (optional) |

---

## Runtime Policy Engine

`ACM.check()` evaluates five constraint types before authorizing an action:

| Check | Field | Example |
|:------|:------|:--------|
| Temporal validity | `expires_at`, `not_before` | Block expired manifests |
| Capability presence | `resource:action` | Is `database:read` granted? |
| Budget limits | `max_cost_per_session`, `max_tokens_per_session` | Limit spend per session |
| Model/tool restrictions | `allowed_models`, `disallowed_tools` | Only allow specific models, block dangerous tools |
| Execution timeout | `max_execution_seconds` | Prevent runaway agents |

```python
result = manifest.check(
    resource="database", action="read",
    tool="query_db", cost=0.02,
    session_cost=0.10, session_tokens=500,
    model="gpt-5", execution_seconds=30,
)
print(result.allowed, result.reason, result.remaining_budget)
```

---

## Project Structure

```
capforge/                  # Core SDK (zero deps)
├── ACM, Capability, Constraints, PolicyDecision
├── Ed25519 crypto, validator, delegation
└── cli/main.py            # Click CLI (6 commands)

capforge_mcp/              # MCP adapter              pip install capforge-mcp
capforge_langgraph/        # LangGraph adapter        pip install capforge-langgraph

examples/                  # Runnable integrations
├── mcp/                   # MCP server with 5 protected tools
├── langgraph/             # LangGraph with ACM wrapper
├── crewai/                # CrewAI tool authorization
├── fastapi/               # FastAPI dependency injection
├── openai_agents/         # OpenAI Agents SDK wrapper
├── audit/                 # Audit logging examples
├── remote/                # Remote policy distribution
├── policy_server/         # Centralized REST API server
├── cli/                   # CLI workflow demo
└── github_actions/        # CI/CD ACM verification

tests/                     # 221 tests, 0 ruff issues, 0 mypy errors
benchmarks/                # 100-it performance benchmarks
```

---

## Documentation

| Document | Purpose |
|:---------|:--------|
| [SPECIFICATION.md](SPECIFICATION.md) | ACM protocol specification v1.0 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Module design, data flow, design decisions |
| [DECISIONS.md](DECISIONS.md) | Architecture Decision Records |
| [CHANGELOG.md](CHANGELOG.md) | Version history (v0.1.0 → v0.6.1) |
| [ROADMAP.md](ROADMAP.md) | Phased milestones |
| [SECURITY.md](SECURITY.md) | Security policy and vulnerability reporting |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution guidelines |

---

## Performance

| Operation | 1 cap | 10 caps | 100 caps | 1000 caps |
|:----------|:-----:|:-------:|:--------:|:---------:|
| Manifest load | ~5 µs | ~10 µs | ~57 µs | ~837 µs |
| Signature verify | ~147 µs | ~173 µs | ~307 µs | ~1838 µs |
| `ACM.check()` | ~3 µs | ~3 µs | ~3 µs | ~3 µs |
| Delegation | ~80 µs | ~81 µs | ~89 µs | ~160 µs |

```bash
python benchmarks/acm_benchmarks.py
```

---

## Contributing

- **Report bugs:** [GitHub Issues](https://github.com/shashank123r/capforge/issues)
- **Discuss ideas:** [GitHub Discussions](https://github.com/shashank123r/capforge/discussions)
- **Read the guide:** [CONTRIBUTING.md](CONTRIBUTING.md)

---

<div align="center">

Built for the AI agent ecosystem — infrastructure for agent authorization.

**Apache 2.0** · [Specification](SPECIFICATION.md) · [GitHub](https://github.com/shashank123r/capforge)

</div>
