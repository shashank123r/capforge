# Roadmap

**CapForge — Agent Capability Manifest (ACM) SDK**

---

## Current Status

**Phase 9.1 — Repository Stabilization** ✅ *Complete (v0.6.0)*

The repository reaches production quality: 216 tests, 0 ruff violations,
0 mypy errors across all 72 source files. All ecosystem integrations — MCP,
audit logging, remote policy distribution, and the Policy Server — are built
and tested.

**Phase 9.2 — Packaging Fix & CI Stabilization** ✅ *Complete (v0.6.1)*

CI pipeline stabilized for clean-machine execution: installation of all 5
subpackages, corrected mypy scope, and the PyPI packaging bug where the
`click` runtime dependency was omitted from core dependencies is fixed.
5 packaging regression tests added.

---

## Phase 10 — Standardization & Ecosystem (Next)

**Target: Q1–Q2 2027**

| Feature | Priority | Status |
|:--------|:---------|:-------|
| Python SDK stability review (API freeze for 1.0) | P0 | ⬜ |
| Additional framework adapters: `capforge-crewai` package | P1 | ⬜ |
| Additional framework adapters: `capforge-openai-agents` package | P1 | ⬜ |
| MCP integration guide | P1 | ⬜ |
| OPA/Rego policy integration example | P1 | ⬜ |
| OpenTelemetry audit export | P1 | ⬜ |
| SPIFFE/SPIRE integration guide | P1 | ⬜ |
| Revocation list support (explicit + short-lived) | P1 | ⬜ |
| Key rotation and management documentation | P2 | ⬜ |
| Security audit preparation | P1 | ⬜ |
| Performance benchmarks (published) | P2 | ⬜ |

**Exit criteria:**
- API frozen for 1.0 release
- At least 2 ecosystem integrations (OPA, OTel) documented with examples
- Revocation mechanism implemented and tested
- At least 2 adapter packages extracted from `examples/` into standalone `pip` packages

---

## Phase 11 — Cross-Language & Standards

**Target: Q3 2027**

| Feature | Priority | Status |
|:--------|:---------|:-------|
| Go reference implementation | P0 | ⬜ |
| Rust reference implementation | P1 | ⬜ |
| TypeScript/JavaScript implementation | P1 | ⬜ |
| CNCF sandbox submission | P1 | ⬜ |
| IETF or similar standards body engagement | P2 | ⬜ |
| Cross-language interoperability tests | P1 | ⬜ |
| Public documentation site (capforge.dev) | P0 | ⬜ |

**Exit criteria:**
- At least 2 non-Python implementations pass the same conformance test suite
- CNCF sandbox proposal drafted
- Public website with specification and documentation

---

## Phase 12 — v1.0 Stable

**Target: Q4 2027**

| Feature | Priority | Status |
|:--------|:---------|:-------|
| v1.0 specification release | P0 | ⬜ |
| Production security audit | P0 | ⬜ |
| Compliance documentation (SOC2, EU AI Act) | P1 | ⬜ |
| Community governance model | P1 | ⬜ |

---

## Future Ideas (Not Yet Scheduled)

| Idea | Notes |
|:-----|:------|
| WASM-based policy enforcement | Run ACM policy checks in browser/serverless |
| VS Code extension | Visual ACM inspection and editing |
| Helm chart for SPIRE + CapForge | Kubernetes-native agent trust infrastructure |
| GitHub App for ACM verification | Automated PR checks |

---

## Completed Phases

| Phase | Version | Key Deliverables |
|:------|:--------|:-----------------|
| **Phase 1** — Foundation & Specification | v0.1.0 | Protocol spec, Pydantic models, JSON Schema, CLI skeleton, 25 tests |
| **Phase 2** — Cryptography & CLI | v0.2.0 | Ed25519 signing, Click CLI (6 commands), delegation, 39 tests |
| **Phase 3a** — CapForge SDK | v0.3.0 | `capforge` package, clean public API, private internals, 56 tests |
| **Phase 3b** — LangGraph Adapter | v0.3.0 | `capforge_langgraph`, `ACMControlledTool`, `wrap_tools()` |
| **Phase 4** — Runtime Policy Engine | v0.4.0 | `ACM.check()`, `PolicyDecision`, budget/constraint evaluation, 100 tests |
| **Phase 5** — Production Showcase | v0.5.0 | CrewAI/FastAPI/OpenAI examples, benchmarks, CI/CD integration, 103 tests |
| **Phase 6** — MCP Integration | v0.6.0 | `capforge_mcp`, `acm_protected()` decorator, 22 tests |
| **Phase 7** — Audit Logging | v0.6.0 | `capforge_audit`, `AuditLogger`, structured events, 34 tests |
| **Phase 8** — Remote Policy Distribution | v0.6.0 | `capforge_remote`, `ACM.fetch()`, caching, 24 tests |
| **Phase 9** — Policy Server | v0.6.0 | `capforge_server`, REST API, signing, key rotation, 33 tests |
| **Phase 9.1** — Repository Stabilization | v0.6.0 | 0 ruff, 0 mypy, 216 tests, `__init__.py` cleanup |
| **Phase 9.2** — Packaging Fix & CI Stabilization | v0.6.1 | click dependency fix, CI subpackage installs, 221 tests, packaging tests |

---

*See [CHANGELOG.md](CHANGELOG.md) for detailed version history and
[DECISIONS.md](DECISIONS.md) for architectural decisions.*
