# Architecture Decision Records

**CapForge — Agent Capability Manifest (ACM) SDK**

This document records significant architectural decisions made during the
development of the ACM protocol and SDK. Each ADR includes the context,
decision, consequences, and status.

---

## ADR-001: SPIFFE ID Format for Agent Identity

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 1

### Context

ACM documents need to identify both the agent being authorized
(`agent.spiffe_id`) and the entity that issued the manifest (`issuer`).
Multiple identity formats exist: SPIFFE, DID (W3C), email addresses, URLs,
or raw public keys.

### Decision

Use the **SPIFFE ID format** (`spiffe://trust-domain/path`) for all identity
fields. The `agent.spiffe_id` and `issuer` fields both use this format. The
`human_sponsor` field uses an email address or SPIFFE ID for human
accountability.

### Consequences

- **Positive:** SPIFFE is a CNCF-graduated standard with broad industry
  adoption for workload identity. Using it aligns ACM with existing
  infrastructure.
- **Positive:** SPIFFE IDs are hierarchical, making delegation chains natural
  to express.
- **Negative:** Not all agent deployments use SPIFFE. Teams without SPIRE
  must mint SPIFFE-formatted IDs via other means.
- **Neutral:** The schema requires the `^spiffe://` pattern but does not
  mandate SPIRE as the identity provider.

---

## ADR-002: Pydantic for Data Modeling

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 1

### Context

ACM documents are JSON objects that must be validated, serialized, and
deserialized. The Python SDK needs a type-safe, well-tested modeling
framework.

### Decision

Use **Pydantic v2+** for all data models.

### Consequences

- **Positive:** Built-in JSON Schema generation, serialization, and field
  validation.
- **Positive:** Type safety via mypy strict mode is straightforward.
- **Positive:** Pydantic is the de facto standard for Python data modeling.
- **Negative:** Additional dependency (~5MB), but widely pre-installed in
  AI/ML environments.

---

## ADR-003: Capability Expression as Resource:Action Pairs

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 1

### Context

ACM needs to express what an agent is allowed to do. Options range from
free-text descriptions to formal policy languages (Rego, Cedar) to simple
resource:action pairs.

### Decision

Use **resource:action pairs** with optional scoping constraints.

### Consequences

- **Positive:** Simple, intuitive, compatible with OAuth RAR.
- **Positive:** Coarse-grained enough for authorization decisions without
  requiring a full policy engine.
- **Negative:** Cannot express complex conditions. Such policies should be
  delegated to OPA.
- **Negative:** The constraints format (string→string) is limited.

---

## ADR-004: Ed25519 for Cryptographic Signing

**Status:** Accepted (Implemented in Phase 2)  
**Date:** 2026-07-22  
**Phase:** 1 (decided), 2 (implemented)

### Context

ACM documents must be cryptographically signed to prevent tampering.

### Decision

Use **Ed25519** for all ACM signing and verification.

### Consequences

- **Positive:** Fast signing (~50μs) and verification (~30μs).
- **Positive:** Small signatures (64 bytes). Compact for JSON embedding.
- **Positive:** Constant-time execution — resistant to timing side-channels.
- **Positive:** Well-supported across all major languages.
- **Negative:** Not quantum-resistant. Future versions may need hybrid or
  post-quantum algorithms.

---

## ADR-005: Separate ACMValidator from Pydantic Models

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 1

### Context

Validation serves two purposes: structural correctness (valid JSON, correct
types) and business logic (not expired, delegation chain valid).

### Decision

**Pydantic** handles structural checks. **ACMValidator** handles business
logic checks.

### Consequences

- **Positive:** Clear separation of concerns.
- **Positive:** Validator can be used independently of Pydantic for non-Python
  implementations.
- **Negative:** Two failure modes (`ValidationError` and `ACMValidationError`)
  — callers must handle both.

---

## ADR-006: Manual CLI Parsing in Phase 1, Click in Phase 2

**Status:** Accepted (Implemented in Phase 2)  
**Date:** 2026-07-22  
**Phase:** 1 (decided), 2 (implemented)

### Context

The CLI needs to parse command-line arguments.

### Decision

Migrate from manual `sys.argv` parsing (Phase 1) to **Click** (Phase 2) for
production-quality argument handling.

### Consequences

- **Positive:** Automatic help text generation, argument validation, shell
  completion support.
- **Positive:** Clean separation of commands via `click.group()`.
- **Negative:** Additional dependency (`click>=8.0`), listed as optional.
- **Neutral:** CLI entry point (`capforge.cli.main:cli`) remains unchanged —
  users upgrading from Phase 1 experience no interface breakage.

---

## ADR-007: Optional Metadata Field for Extensibility

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 1

### Context

Different deployments need to attach custom data to ACM documents.

### Decision

Include a **`metadata` field** of type `object` with
`additionalProperties: true`.

### Consequences

- **Positive:** Framework adapters can attach integration-specific data.
- **Positive:** Future protocol versions can add standard metadata keys
  without breaking backwards compatibility.
- **Negative:** Metadata is not validated by the core protocol.
- **Negative:** Metadata semantics are implementation-defined.

---

## ADR-008: Canonical JSON for Signature Stability

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 2

### Context

Signing requires a deterministic byte representation of the ACM document.
Different JSON serializers may produce different outputs (key ordering,
whitespace, Unicode handling).

### Decision

Define a **canonical JSON format** for signing:
1. Remove the `signature` field before serialization.
2. Sort all keys lexicographically.
3. Use compact encoding (`separators=(",", ":")`).
4. No trailing newline.

### Consequences

- **Positive:** Signatures are deterministic across implementations.
- **Positive:** Simple algorithm — easy to reimplement in Go, Rust, JS.
- **Negative:** Not compatible with JSON Canonicalization Scheme (JCS,
  RFC 8785). If JCS becomes standard, ACM may adopt it in a future version.

---

## ADR-009: Type-Narrowed Key Loading

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 2

### Context

The `cryptography` library's `load_pem_private_key()` returns a union of all
supported private key types. Passing a non-Ed25519 key would cause confusing
errors downstream.

### Decision

All key-loading functions perform explicit `isinstance()` type narrowing and
raise `TypeError` with a clear message if the key is not the expected type.

### Consequences

- **Positive:** Fail-fast with descriptive errors instead of cryptic
  cryptography exceptions.
- **Positive:** mypy --strict accepts the narrowed return type.
- **Negative:** Additional `isinstance` check adds ~1μs overhead.

---

## ADR-010: PEM-Only Key Format

**Status:** Accepted  
**Date:** 2026-07-22  
**Phase:** 2

### Context

ACM keys must be stored and exchanged. Supporting multiple serialization
formats (PEM, DER, raw bytes) increases complexity and testing surface.

### Decision

Support **PEM format only** for key storage:
- Private keys: PKCS#8 PEM
- Public keys: SubjectPublicKeyInfo PEM

### Consequences

- **Positive:** PEM is the standard format used by OpenSSL, Kubernetes, and
  most PKI infrastructure.
- **Positive:** Human-readable (base64 text) — easier to debug.
- **Negative:** PEM files are larger than raw bytes (~200 bytes vs 32 bytes
  for Ed25519). Acceptable given Ed25519 keys are already tiny.

---

## ADR-011: Adapter Interface as Protocol Classes

**Status:** Accepted (Designed in Phase 3)  
**Date:** 2026-07-22  
**Phase:** 3

### Context

ACM needs to integrate with AI frameworks for runtime capability checking
at agent execution time. Core `capforge` must remain framework-agnostic, but
adapters need a stable, typed contract to implement.

### Decision

Define adapter interfaces as **Python `Protocol` classes** in the public
CapForge API surface. This provides:

- **Structural subtyping** — Adapters don't need to inherit from CapForge base
  classes; they just need to match the protocol.
- **Zero import of adapters by core** — Core defines the protocol; adapters
  implement it. Core never imports adapters.
- **Backwards compatibility** — New methods can be added to protocols with
  default implementations over time.

### Consequences

- **Positive:** Loose coupling — adapters and core evolve independently.
- **Positive:** Type-safe — mypy can verify that adapters conform to the
  interface without runtime checks.
- **Positive:** Familiar pattern — Protocol classes are the standard Python
  idiom for interfaces.
- **Negative:** Only checked at type-check time, not at runtime (no `ABCMeta`
  enforcement). Acceptable because adapters are tested separately.

---

## ADR-012: Python Entry Points for Plugin Discovery

**Status:** Accepted (Designed in Phase 3)  
**Date:** 2026-07-22  
**Phase:** 3

### Context

Framework adapters must be discoverable at runtime without manual registration.
Multiple discovery mechanisms exist: Python entry points, environment variables,
configuration files, or import-time side effects.

### Decision

Use **Python entry points** (`importlib.metadata.entry_points()`) via the
`capforge.adapters` entry point group.

Each adapter registers itself in its own `pyproject.toml`:

```toml
[project.entry-points."capforge.adapters"]
langgraph = "capforge_langgraph:adapter"
```

CapForge core discovers adapters lazily:

```python
def discover_adapters() -> dict[str, type]:
    eps = entry_points(group="capforge.adapters")
    return {ep.name: ep.load() for ep in eps}
```

### Consequences

- **Positive:** Auto-registration — `pip install capforge-langgraph` makes the
  adapter immediately available without configuration.
- **Positive:** Lazy loading — adapters are imported only when accessed.
- **Positive:** Standard mechanism — battle-tested by pytest, flake8, pluggy.
- **Positive:** Works across all Python package managers (pip, uv, poetry,
  pdm).
- **Negative:** Entry points are metadata-only — the adapter module is not
  imported until `ep.load()` is called. This is correct behavior but must be
  documented.

---

## ADR-013: Zero Core Dependency on AI Frameworks

**Status:** Accepted (Implemented in Phase 3b)  
**Date:** 2026-07-22  
**Phase:** 3

### Context

ACM documents are used in AI agent contexts. If `capforge` depends on any
framework (LangGraph, CrewAI, etc.), it either:
- Forces all users to install that framework, or
- Must manage optional dependencies for every framework, creating a
  combinatorial explosion of optional dependency groups.

### Decision

**`capforge` MUST have zero dependencies on any AI framework.** Framework
adapters are released as separate packages with their own versioning and
dependency chains.

Package responsibilities:

| Package | Depends On |
|:--------|:-----------|
| `capforge` | pydantic, cryptography |
| `capforge-langgraph` | capforge, langgraph |
| `capforge-crewai` | capforge, crewai (future) |
| `capforge-openai-agents` | capforge, openai-agents (future) |

Adapters are suffixed with `-{framework}` after the `capforge` prefix.

### Consequences

- **Positive:** Users install only what they need. A LangGraph user installs
  `capforge` + `capforge-langgraph`. A non-framework user installs just
  `capforge`.
- **Positive:** Independent versioning — an adapter can be updated without
  releasing a new `capforge` version.
- **Positive:** Framework version conflicts are isolated to individual adapter
  packages.
- **Negative:** More packages to maintain. Each adapter needs its own CI,
  tests, and release cycle.
- **Negative:** Cross-adapter features (e.g., ACM shared between LangGraph and
  CrewAI) require coordination across packages.

---

## ADR Log

| ADR | Title | Status | Phase |
|:----|:------|:-------|:------|
| 001 | SPIFFE ID Format | ✅ | 1 |
| 002 | Pydantic for Data Modeling | ✅ | 1 |
| 003 | Resource:Action Capability Expression | ✅ | 1 |
| 004 | Ed25519 for Signing | ✅ | 2 |
| 005 | Separate Validator from Models | ✅ | 1 |
| 006 | Manual CLI → Click Migration | ✅ | 2 |
| 007 | Optional Metadata Field | ✅ | 1 |
| 008 | Canonical JSON Format | ✅ | 2 |
| 009 | Type-Narrowed Key Loading | ✅ | 2 |
| 010 | PEM-Only Key Format | ✅ | 2 |
| 011 | Adapter Interface as Protocol Classes | ✅ | 3 |
| 012 | Python Entry Points for Plugin Discovery | ✅ | 3 |
| 013 | Zero Core Dependency on AI Frameworks | ✅ | 3 |

---

*This document was last updated for Phase 5 (2026-07-22). Add new ADRs for
each significant architectural decision in subsequent phases.*
