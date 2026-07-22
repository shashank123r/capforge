# Architecture

**CapForge — Agent Capability Manifest (ACM) SDK**

This document describes the architecture, module design, data flow, and
design principles of the CapForge SDK. It is a living document that evolves
with each phase.

**Current Phase:** 8 (Remote Policy Distribution)
**Last Updated:** 2026-07-22

---

## Table of Contents

1. [Design Principles](#1-design-principles)
2. [Package Structure](#2-package-structure)
3. [Module Responsibilities](#3-module-responsibilities)
4. [Public API](#4-public-api)
5. [Data Flow](#5-data-flow)
6. [Design Decisions](#6-design-decisions)

---

## 1. Design Principles

### 1.1 Clean Public API

The SDK exposes a minimal, intuitive API:

```python
from capforge import ACM, Capability, Constraints

# Create → Sign → Save → Load → Verify → Check
manifest = ACM.create(...)
manifest.sign(key).save(path)
loaded = ACM.load(path)
loaded.verify(trusted_keys=...)
loaded.check(resource, action, ...)
```

Internal implementation details are hidden behind `_`-prefixed modules.
Users import from `capforge` — never from `capforge._*`.

### 1.2 Protocol, Not Platform

ACM is a document format and signing protocol, not a runtime platform.

**CapForge does not define:**
- How agents execute (LangGraph, CrewAI handle this)
- How policies are evaluated (OPA handles this)
- How audit records are stored (OTel handles this)
- How identities are issued (SPIFFE handles this)

**CapForge defines:**
- A signed JSON document format (the ACM)
- A canonical JSON algorithm for deterministic signing
- A capability expression model (resource:action pairs)
- A delegation model with scope narrowing
- A trust model with root keys and chain of custody
- A runtime policy engine for authorization decisions

### 1.3 Extensibility Through Metadata

The `metadata` field on ACM documents supports implementation-specific
annotations, framework-specific configuration, compliance labels, and version
tags.

### 1.4 Zero Framework Dependency

The CapForge core has **zero dependencies** on any AI framework. Framework
adapters (LangGraph, CrewAI, etc.) are separate packages.

---

## 2. Package Structure

```
capforge/                           # Package root (7 private modules, 1 CLI)
├── __init__.py                     # Public API exports
├── _version.py                     # Dynamic version (importlib.metadata)
├── _exceptions.py                  # Exception hierarchy
├── _model.py                       # Pydantic data models
├── _crypto.py                      # Ed25519 signing/verification
├── _validator.py                   # Temporal + delegation validation
├── _delegation.py                  # Delegation scope narrowing
├── _acm.py                         # Main ACM class
├── _policy.py                      # Runtime policy engine (Phase 4)
├── py.typed                        # PEP 561 type marker
└── cli/
    ├── __init__.py
    └── main.py                     # Click CLI (6 commands)

tests/                              # 183 tests (10 files)
├── test_remote.py                  # 24 tests (Phase 8)
├── test_audit.py                   # 34 tests (Phase 7)
├── test_mcp.py                     # 22 tests (Phase 6)
├── test_acm.py                     # 30 tests
├── test_crypto.py                  # 14 tests
├── test_policy.py                  # 34 tests (Phase 4)
├── test_langgraph_adapter.py       # 10 tests
├── test_model.py                   # 7 tests
├── test_validator.py               # 5 tests
└── test_version.py                 # 3 tests (Phase 5)

capforge_langgraph/                 # LangGraph adapter (separate package)
├── __init__.py
├── _tool_wrapper.py
└── pyproject.toml

capforge_mcp/                       # MCP adapter (separate package, Phase 6)
├── __init__.py
├── _tool_wrapper.py
├── _exceptions.py
└── pyproject.toml

capforge_audit/                     # Audit logging (separate package, Phase 7)
├── __init__.py
├── events.py
├── formatters.py
├── logger.py
└── pyproject.toml

capforge_remote/                    # Remote policy distribution (Phase 8)
├── __init__.py
├── client.py
├── cache.py
├── fetcher.py
├── exceptions.py
└── pyproject.toml

examples/                           # Production showcase (Phase 5)
├── langgraph/                      # LangGraph integration
├── crewai/                         # CrewAI integration
├── fastapi/                        # FastAPI ACM dependencies
├── openai_agents/                  # OpenAI Agents SDK
├── cli/                            # CLI workflow
├── github_actions/                 # CI/CD verification
└── policy/                         # Runtime policy engine

spec/                               # Protocol specification
├── acm-schema.json                 # JSON Schema (Draft 2020-12)
└── examples/
    ├── valid-acm.json
    ├── minimal-acm.json
    └── expired-acm.json

benchmarks/                         # Performance benchmarks
└── acm_benchmarks.py
```

### Naming Convention

- **Public modules:** `capforge/__init__.py` (re-exports the public API)
- **Private modules:** All modules prefixed with `_` (e.g., `_acm.py`, `_model.py`)
- **Public classes:** `ACM`, `Capability`, `Constraints`, `PolicyDecision`
- **Internal classes:** Prefixed with `_` (e.g., `_ACMModel`, `_AgentInfo`,
  `RuntimeEvaluator`, `BudgetEvaluator`)

---

## 3. Module Responsibilities

### `capforge/_exceptions.py`

Exception hierarchy — all inheriting from `ACMError`:

```
ACMError
├── ACMValidationError     — Schema or business rule violation
├── ACMSignatureError      — Signature verification failure
├── ACMExpiredError        — Document expired or not yet valid
└── ACMInvalidError        — Structurally invalid document
```

### `capforge/_model.py`

Pydantic models mirroring the ACM JSON Schema:

| Class | Visibility | Description |
|:------|:-----------|:------------|
| `Capability` | **Public** | Resource:action pair with optional constraints |
| `Constraints` | **Public** | Global limits (cost, tokens, models, tools, time) |
| `_AgentInfo` | Private | Agent identity (SPIFFE + model + provider) |
| `_ACMModel` | Private | Internal ACM document model with validation |

`_ACMModel` provides:
- Structural validation (SPIFFE patterns, version const, minimum capabilities)
- `is_expired()` and `is_valid_now()` temporal checks

### `capforge/_crypto.py`

Ed25519 cryptographic operations:

| Function | Purpose |
|:---------|:--------|
| `generate_private_key()` | Create a new Ed25519 key pair |
| `canonical_json(acm_dict)` | Deterministic JSON for signing |
| `sign(canonical_bytes, key)` | Return base64 signature |
| `verify(canonical_bytes, sig, key)` | Verify signature |
| `sign_dict(acm_dict, key)` | Canonicalize + sign |
| `verify_dict(acm_dict, sig, key)` | Canonicalize + verify |
| `load_private_key(path)` | Load PEM private key |
| `load_public_key(path)` | Load PEM public key |
| `write_key_pair(key, ...)` | Save PEM key pair to files |

### `capforge/_validator.py`

Business-logic validation that Pydantic cannot express:
- Temporal bounds (`expires_at`, `not_before`)
- Delegation chain SPIFFE ID validity

Exposes a single function: `validate(acm: _ACMModel, ...) -> None`.

### `capforge/_delegation.py`

Delegation scope narrowing logic:
- Validates child capabilities are a subset of parent capabilities
- Builds delegation chain (parent chain + parent issuer)
- Returns a new `_ACMModel` for the delegated document

### `capforge/_policy.py` (Phase 4)

Runtime authorization engine. Transforms "does this capability exist?" into
"may this action execute right now?":

| Component | Role |
|:----------|:-----|
| `RuntimeEvaluator` | Orchestrates all checks: temporal → capability → model → tool → execution time → cost → tokens |
| `BudgetEvaluator` | Evaluates cost and token limits against session budgets |
| `ConstraintEvaluator` | Evaluates model restrictions, disallowed tools, execution timeouts |
| `PolicyDecision` | **Public** dataclass with `allowed`, `reason`, `failed_constraint`, `remaining_budget` |

All evaluators are private. The only public interface is `ACM.check()`.

### `capforge/_acm.py`

The main `ACM` class — the public interface for all SDK operations:

| Method | Returns | Description |
|:-------|:--------|:------------|
| `ACM.create(...)` | `ACM` | Factory: create a new manifest |
| `ACM.load(source)` | `ACM` | Factory: load from file or dict |
| `manifest.sign(key)` | `ACM` | Sign with Ed25519 (PEM path or key object) |
| `manifest.verify(trusted_keys=...)` | `None` | Temporal + optional crypto (raises on failure) |
| `manifest.save(path)` | `str` | Save to file, returns JSON string |
| `manifest.delegate(...)` | `ACM` | Create delegated ACM with narrowed scope |
| `manifest.check(...)` | `PolicyDecision` | Runtime authorization decision |
| `manifest.has_capability(r, a)` | `bool` | Check capability presence |
| `manifest.get_capability(r, a)` | `Capability\|None` | Get capability by resource/action |
| `manifest.is_valid()` | `bool` | Temporal validity window check |
| `manifest.is_expired()` | `bool` | Expiry check |
| `manifest.to_dict()` | `dict` | Export as dictionary |
| `manifest.to_json()` | `str` | Export as pretty-printed JSON |

Property accessors: `spiffe_id`, `capabilities_list`, `constraints_obj`,
`sponsor`, `issuer`, `expires_at`, `not_before`, `delegation_chain`,
`signature`, `metadata`, `acm_version`, `agent_model`, `agent_provider`.

### `capforge/cli/main.py`

Click-based CLI with 6 commands:

| Command | Purpose |
|:--------|:---------|
| `capforge keygen` | Generate Ed25519 key pair |
| `capforge create` | Create and optionally sign an ACM document |
| `capforge verify` | Verify ACM (temporal + optional crypto) |
| `capforge validate` | Temporal + structural validation only |
| `capforge info` | Display human-readable ACM information |
| `capforge delegate` | Create delegated ACM with narrowed scope |

Note: There is no `capforge check` CLI command. Runtime authorization
(`ACM.check()`) is available via the Python SDK.

### `capforge_mcp/_tool_wrapper.py` (Phase 6)

ACM-protected MCP tool wrapper for the Model Context Protocol:

| Function / Class | Description |
|:-----------------|:------------|
| `acm_protected(acm, resource, action, ...)` | Decorator wrapping MCP tool functions with ``ACM.check()`` |
| `ACMProtectedMCP(name, acm)` | ``FastMCP`` wrapper with ACM-protected tool registration |

**Integration patterns:**

1. **Decorator pattern** — Works with any ``FastMCP`` instance:
   ```python
   from capforge_mcp import acm_protected
   mcp = FastMCP("Server")
   @mcp.tool()
   @acm_protected(acm=manifest, resource="email", action="send")
   def send_email(to: str, body: str) -> str: ...
   ```

2. **Wrapper pattern** — Uses ``ACMProtectedMCP`` for zero-boilerplate:
   ```python
   from capforge_mcp import ACMProtectedMCP
   mcp = ACMProtectedMCP("Server", acm=manifest)
   @mcp.tool(resource="email", action="send")
   def send_email(to: str, body: str) -> str: ...
   ```

### `capforge_mcp/_exceptions.py` (Phase 6)

| Exception | Description |
|:----------|:------------|
| `MCPPermissionError` | Raised when ACM denies an MCP tool invocation. Provides ``to_mcp_error`` property with structured error format (code -32000, data.tool, data.constraint, data.reason, data.remaining_budget). |

### `capforge_audit/logger.py` (Phase 7)

Production-ready audit logging for authorization decisions:

| Component | Description |
|:----------|:------------|
| `AuditLogger` | Collects ``AuditEvent`` records and dispatches to handlers. ``store_events=True`` for in-memory inspection. |
| `console_handler` | Built-in handler: single-line ``[ACM ALLOW] / [ACM DENY]`` to stdout |
| `json_handler(path)` | Built-in handler: JSON Lines append to file |
| `logging_handler(logger, level)` | Built-in handler: Python logging integration |
| `measure()` | Context helper that times execution and dispatches to logger |

### `capforge_audit/events.py` (Phase 7)

| Class | Description |
|:------|:------------|
| `AuditEvent` | 17-field dataclass: timestamp, agent_spiffe_id, sponsor, resource, action, tool, allowed, reason, failed_constraint, execution_time_ms, remaining_budget, model, cost, session_cost, session_tokens, execution_seconds, metadata |

### `capforge_audit/formatters.py` (Phase 7)

| Function | Description |
|:---------|:------------|
| `format_console(event)` | Single-line ``[ACM ALLOW] agent=... resource=... (took=0.51ms)`` |
| `format_json(event)` | Compact JSON Lines format for log aggregation |
| `format_event(event)` | Multi-line block format with all fields |

**Audit data flow:**

```
ACM.check(resource, action, logger=logger)
  │
  ├── _make_recorder(logger, acm, ...)
  │     ├── If logger is None → no-op lambda
  │     └── If logger provided → measure() times execution
  │
  ├── [evaluate checks → PolicyDecision]
  │     └── record(decision)  ← AFTER decision, never before!
  │           └── AuditLogger.log(...) → handlers + in-memory store
  │
  └── return PolicyDecision
```

---

### `capforge_langgraph/_tool_wrapper.py` (Phase 3b)

ACM-controlled LangGraph tool wrapper:

| Class / Function | Description |
|:-----------------|:------------|
| `ACMControlledTool` | Wraps a LangChain `BaseTool` with ACM authorization checks |
| `wrap_tools()` | Convenience to wrap multiple tools with matching capabilities |

`ACMControlledTool` overrides `invoke()`/`ainvoke()` to:
1. Check ACM temporal validity (`is_valid()`)
2. Check capability presence (`has_capability(resource, action)`)
3. Check runtime constraints via `ACM.check()`
4. Delegate to the inner tool if all checks pass

The adapter uses **only the public CapForge API** (`capforge.ACM`,
`capforge.Capability`). No private internal modules are imported.

---

## 4. Public API

### Import Paths

```python
from capforge import ACM              # Main class
from capforge import Capability       # Capability data model
from capforge import Constraints      # Constraints data model
from capforge import PolicyDecision   # Authorization decision result
from capforge import __version__      # Package version
```

### User-Facing API Pattern

```python
# Create
manifest = ACM.create(
    spiffe_id="spiffe://org/agent/bot",
    sponsor="user@org.com",
    capabilities=[Capability(resource="kb", action="read")],
    constraints=Constraints(max_cost_per_session=0.05),
    ttl=3600,
)

# Sign & persist
manifest.sign("my-key.pem").save("manifest.json")

# Load & verify
loaded = ACM.load("manifest.json")
loaded.verify(trusted_keys=["root.pub"])

# Runtime authorization
result = loaded.check(resource="kb", action="read")
print(result.allowed)  # True
```

### Error Handling

```python
from capforge import ACMError
from capforge._exceptions import ACMExpiredError, ACMSignatureError

try:
    manifest.verify(trusted_keys=["root.pub"])
except ACMExpiredError:
    print("Manifest has expired")
except ACMSignatureError:
    print("Signature verification failed")
```

---

## 5. Data Flow

### ACM Creation Flow

```
User code or CLI
    │
    ├── Provides: SPIFFE ID, sponsor, capabilities, constraints
    │
    ▼
ACM.create()
    │
    ├── Constructs _ACMModel (Pydantic validates)
    │   └── Validates: version="1.0", SPIFFE patterns, min 1 capability
    │
    ▼
ACM instance (wraps _ACMModel)
    │
    ├── manifest.sign(key)
    │   ├── Canonicalizes JSON (sorted keys, compact, no signature field)
    │   ├── Signs with Ed25519
    │   └── Stores base64 signature in model
    │
    ▼
ACM Document (JSON file or dict)
```

### ACM Verification Flow

```
ACM Document (JSON or dict)
    │
    ▼
ACM.load(source)
    │
    ├── Parses JSON
    ├── Constructs _ACMModel (Pydantic structural validation)
    │
    ▼
ACM instance
    │
    ├── manifest.verify()
    │   │
    │   ├── _validator.validate(_ACMModel)
    │   │   ├── Temporal check (expires_at, not_before)
    │   │   └── Delegation chain SPIFFE check
    │   │
    │   ├── [If trusted_keys provided]
    │   │   ├── Re-canonicalize JSON (without signature)
    │   │   ├── Verify signature against each trusted key
    │   │   └── Raise ACMSignatureError if none match
    │   │
    │   ▼
    │   Pass / Raise
```

### Runtime Authorization Flow

```
ACM.check(resource, action, **kwargs)
    │
    ▼
RuntimeEvaluator.check()
    │
    ├── 1. Temporal check
    │     ├── Is the ACM expired?
    │     └── Has not_before been reached?
    │
    ├── 2. Capability check
    │     └── Does (resource, action) exist in the manifest?
    │
    ├── 3. ConstraintEvaluator
    │     ├── Is the model allowed?
    │     ├── Is the tool blocked?
    │     └── Is execution time within limits?
    │
    └── 4. BudgetEvaluator
          ├── Is session cost within budget?
          └── Are session tokens within budget?
    │
    ▼
PolicyDecision(allowed, reason, failed_constraint, remaining_budget)
```

### Delegation Flow

```
Parent ACM (signed)
    │
    ▼
ACM.delegate(child_spiffe_id, capabilities, ...)
    │
    ├── Validate child capabilities ⊆ parent capabilities
    ├── Build delegation chain (parent chain + parent issuer)
    ├── Create child _ACMModel with narrowed scope
    └── [If key provided] Sign child
    │
    ▼
Child ACM (delegated, scoped, optionally signed)
```

---

## 6. Design Decisions

See [DECISIONS.md](DECISIONS.md) for all 13 Architecture Decision Records.

| ADR | Title | Phase |
|:----|:------|:------|
| 001 | SPIFFE ID Format | 1 |
| 002 | Pydantic for Data Modeling | 1 |
| 003 | Resource:Action Capability Expression | 1 |
| 004 | Ed25519 for Signing | 2 |
| 005 | Separate Validator from Models | 1 |
| 006 | Manual CLI → Click Migration | 2 |
| 007 | Optional Metadata Field | 1 |
| 008 | Canonical JSON Format | 2 |
| 009 | Type-Narrowed Key Loading | 2 |
| 010 | PEM-Only Key Format | 2 |
| 011 | Adapter Interface as Protocol Classes | 3 |
| 012 | Python Entry Points for Plugin Discovery | 3 |
| 013 | Zero Core Dependency on AI Frameworks | 3 |

---

*This document was last updated for Phase 5 (Production Showcase, 2026-07-22).*
