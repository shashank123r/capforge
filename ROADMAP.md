# Roadmap

**acm-py — Agent Capability Manifest**

---

## Current Status

**Phase 3 — Framework Adapter Architecture** ✅ *Architecture Designed*

The adapter interface, plugin discovery mechanism, and framework interaction
patterns have been designed and documented. Implementation begins on approval.

---

## Phase 3 — Framework Adapters (Implementation)

**Target: Q4 2026**

### Step 3a — Core Adapter Interfaces (P0)

| Feature | Priority | Status |
|:--------|:---------|:-------|
| `CapabilityChecker` protocol class | P0 | ⬜ |
| `ManifestResolver` protocol class | P0 | ⬜ |
| `TrustProvider` protocol class | P0 | ⬜ |
| `ExecutionContext` data class | P0 | ⬜ |
| `ACMAdapter` protocol class | P1 | ⬜ |
| `discover_adapters()` function (entry points) | P0 | ⬜ |
| `adapter_registry` module | P1 | ⬜ |

### Step 3b — `acm check` CLI Command (P0)

| Feature | Priority | Status |
|:--------|:---------|:-------|
| `acm check --manifest --capability` command | P0 | ⬜ |
| Constraint evaluation (cost, tokens, models, tools) | P0 | ⬜ |
| ExecutionContext CLI argument parsing | P1 | ⬜ |

### Step 3c — Framework Adapter Packages (P0)

| Feature | Priority | Status |
|:--------|:---------|:-------|
| `acm-langgraph` — LangGraph middleware adapter | P0 | ⬜ |
| `acm-crewai` — CrewAI tool wrapper adapter | P0 | ⬜ |
| Integration test suite with real frameworks | P1 | ⬜ |
| Framework adapter documentation with examples | P1 | ⬜ |

### Step 3d — Additional Adapters (P1)

| Feature | Priority | Status |
|:--------|:---------|:-------|
| `acm-autogen` — AutoGen agent wrapper adapter | P1 | ⬜ |
| `acm-openai-agents` — OpenAI Agents SDK adapter | P1 | ⬜ |
| `acm-haystack` — Haystack pipeline adapter | P2 | ⬜ |
| `acm-llamaindex` — LlamaIndex agent adapter | P2 | ⬜ |

**Exit criteria:**
- `CapabilityChecker`, `ManifestResolver`, `TrustProvider` interfaces live in
  `acm.adapters` module with full tests
- `discover_adapters()` correctly finds installed adapters via entry points
- `acm check` command works for runtime capability verification
- At least 2 framework adapters (`acm-langgraph`, `acm-crewai`) working and
  tested with real framework instances
- 70+ tests, all passing
- Framework adapter documentation with runnable examples

---

## Phase 4 — Ecosystem & Integration

**Target: Q1 2027**

| Feature | Priority | Status |
|:--------|:---------|:-------|
| OPA/Rego policy integration example | P1 | ⬜ |
| OpenTelemetry audit export | P1 | ⬜ |
| SPIFFE/SPIRE integration guide | P1 | ⬜ |
| Revocation list support (explicit + short-lived) | P1 | ⬜ |
| Key rotation and management documentation | P2 | ⬜ |
| Performance benchmarking | P2 | ⬜ |
| Security audit preparation | P1 | ⬜ |

**Exit criteria:**
- At least 2 ecosystem integrations (OPA, OTel) documented with runnable examples
- Revocation mechanism implemented and tested
- Performance benchmarks published

---

## Phase 5 — Standardization & Cross-Language

**Target: Q2–Q3 2027**

| Feature | Priority | Status |
|:--------|:---------|:-------|
| Go reference implementation | P0 | ⬜ |
| Rust reference implementation | P1 | ⬜ |
| TypeScript/JavaScript implementation | P1 | ⬜ |
| CNCF sandbox submission | P1 | ⬜ |
| IETF or similar standards body engagement | P2 | ⬜ |
| Cross-language interoperability tests | P1 | ⬜ |
| Public specification publication (acm-py.dev) | P0 | ⬜ |

**Exit criteria:**
- At least 2 non-Python implementations pass the same conformance test suite
- CNCF sandbox proposal submitted
- Public website with specification and documentation

---

## Future Ideas (Not Yet Scheduled)

| Idea | Notes |
|:-----|:------|
| WASM-based policy enforcement | Run ACM policy checks in browser/serverless |
| Blockchain-based attestation | Append-only audit with smart contract verification |
| VS Code extension | Visual ACM inspection and editing |
| GitHub Actions integration | ACM verification in CI/CD pipelines |
| Helm chart for SPIRE + ACM | Kubernetes-native agent trust infrastructure |

---

*See [DECISIONS.md](DECISIONS.md) for the rationale behind architectural choices.*
