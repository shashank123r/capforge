# Changelog

All notable changes to the **CapForge** project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Documentation

- **Comprehensive documentation overhaul** — Reviewed and improved every
  documentation file from the perspective of a developer discovering CapForge
  for the first time:
  - **README.md** — Complete rewrite with improved tagline ("Policy-as-Code SDK
    for AI agents"), `ACM.check()` shown first in Quick Start, expanded FAQ (9
    questions covering common questions), added "When to Use / When NOT to Use"
    guidance, real-world use cases section, and updated test count to 103
  - **CONTRIBUTING.md** — Complete rewrite: replaced all `acm-py`→`capforge`
    naming, fixed git clone URL, fixed `mypy acm/`→`mypy capforge/`, added
    adapter development instructions, fixed version references
  - **SECURITY.md** — Complete rewrite: replaced all `acm-py`→`capforge` naming,
    updated module paths (`acm/crypto.py`→`capforge/_crypto.py`), updated
    supported versions from `0.1.x` to `0.4.x`/`0.5.x`, added threat model
    table with 6 scenarios, updated reporting email and PGP key section
  - **ARCHITECTURE.md** — Rewrite: added `_policy.py` module to module listing,
    updated test counts to 103, added `examples/` directory structure, updated
    "last-updated" to Phase 5, added runtime authorization flow description,
    added CLI architecture section
  - **ROADMAP.md** — Rewrite: current status updated to Phase 5, all
    `acm-py`→`capforge` naming fixed, completed phases table added, phases
    renumbered to match actual project state
  - **DECISIONS.md** — All `acm-py`→`capforge` naming fixed throughout ADR
    records; ADR-013 status updated to "Implemented"; ADR-006 CLI entry point
    reference updated
  - **README.md SPEC.md link** — Fixed: `SPECIFICATION.md`→`SPEC.md` to match
    the actual filename in the repository

---

## [0.4.1] — 2026-07-22 — Dynamic Version Resolution

> Fixes the version drift bug where ``capforge.__version__`` returned
> ``0.1.0`` while the installed package was ``0.4.0``. The version is now
> derived from installed package metadata.

### Fixed

- **GitHub Actions CI** — Fixed `ModuleNotFoundError: No module named 'langchain_core'`
  by adding `-e capforge_langgraph/` to the pip install step. The LangGraph
  adapter tests (`tests/test_langgraph_adapter.py`) require `langchain-core`
  and `langgraph` as transitive dependencies, which weren't installed by
  `pip install -e ".[dev]"` alone.
- **GitHub Actions CI** — Fixed `mypy: error: Cannot read file 'acm'`
  by changing `mypy acm/` to `mypy capforge/` after the package rename.
- **`capforge.__version__`** — Now derived dynamically from
  `importlib.metadata.version("capforge")` with a `"0.0.0.dev0"` fallback
  for development. This ensures the version always matches the installed
  package metadata (single source of truth: `pyproject.toml`), preventing
  the bug where `__version__` returned `"0.1.0"` while `pip show` reported
  `"0.4.0"`.

### Added

- **`tests/test_version.py`** — 3 tests verifying:
  - `capforge.__version__` is a non-empty string
  - `capforge.__version__` matches `importlib.metadata.version("capforge")`
  - `importlib.metadata.version` matches `pyproject.toml`
- **Production examples** (`examples/`):
  - `examples/langgraph/README.md` + `requirements.txt` — polished LangGraph
    example documentation with architecture diagram and expected output
  - `examples/crewai/` — ACM-controlled CrewAI tool wrapper
    (`ACMControlledCrewTool`) with README, requirements.txt, architecture
    diagram, and runnable example demonstrating authorized/unauthorized/expired
    scenarios
  - `examples/fastapi/` — FastAPI ACM dependency injection with `require_acm()`
    and `require_capability()` dependencies; full README with curl test
    commands, architecture diagram, and runnable server
  - `examples/openai_agents/` — ACM-controlled OpenAI Agents SDK function tool
    wrapper (`ACMControlledFunctionTool`) with README, architecture diagram,
    and runnable example
  - `examples/cli/` — Bash script (`run_cli_examples.sh`) demonstrating the
    full CLI workflow: keygen -> create -> info -> verify -> validate -> delegate
    -> Python SDK check; README with workflow diagram and command reference
  - `examples/github_actions/` — `verify_acm.yml` workflow that validates ACM
    structural integrity, verifies cryptographic signature, and checks required
    capabilities as a deployment gate; README with setup instructions and
    security notes
  - `examples/policy/README.md` + `requirements.txt` — documentation for the
    runtime policy engine example with all 7 scenarios
- **Performance benchmarks** (`benchmarks/`):
  - `benchmarks/acm_benchmarks.py` — standalone benchmark script measuring
    manifest load, signature verification, `ACM.check()`, and delegation at
    1, 10, 100, and 1000 capabilities (100 iterations each)
  - `benchmarks/README.md` — methodology, running instructions, and expected
    results table
- **All example READMEs include**: architecture diagrams (ASCII), expected
  output, quick start instructions, and related documentation links

### Changed

- **`capforge/_version.py`** — Replaced static `__version__ = "0.1.0"` with
  dynamic resolution via `importlib.metadata.version("capforge")`.
- **Package version** bumped from `0.4.0` to `0.4.1`.
- **README.md** — Completely rewritten for Phase 5 with:
  - Framework integration sections (LangGraph, CrewAI, FastAPI, OpenAI Agents
    SDK) with code snippets
  - CI/CD integration section (GitHub Actions)
  - Benchmarks results table
  - Updated project structure showing all examples and benchmarks
  - Updated features table with Phase 5 additions
- **All example code files** — ruff-clean (0 issues), proper imports, no
  ambiguous characters, no unused variables

### Documentation

- Every example directory now has: `README.md`, `requirements.txt`, and
  architecture diagram in the README
- Every example README documents: prerequisites, usage, expected output,
  architecture, and related documentation

---

## [0.4.0] — 2026-07-22 — Runtime Policy Engine (Phase 4)

> Transforms CapForge from a static manifest library into a runtime
> authorization engine: "May this action execute right now?"

### Added

- **Runtime policy engine** (`capforge/_policy.py`):
  - `ACM.check(resource, action, *, tool, cost, session_cost, ...)` — runtime
    authorization decision API returning structured `PolicyDecision`
  - `PolicyDecision` dataclass with `allowed`, `reason`,
    `failed_constraint`, and `remaining_budget` fields
  - `RuntimeEvaluator` — orchestrates all checks: temporal validity,
    capability presence, budget (cost + tokens), model restrictions,
    tool blocks, and execution time limits
  - `BudgetEvaluator` — evaluates cost and token constraints against
    session budgets
  - `ConstraintEvaluator` — evaluates allowed models, disallowed tools,
    and execution time limits
  - `PolicyDecision` exported from `capforge` (public API)
  - All internal evaluators are private implementation details
- **Policy test suite** (34 tests):
  - Allowed action, missing capability, expired manifest
  - Cost limit exceeded, token budget exceeded, blocked tool
  - Invalid model, execution timeout, `not_before` future
  - Combined multi-constraint scenarios
  - Unit tests for BudgetEvaluator and ConstraintEvaluator
- **Example** (`examples/policy/runtime_checks.py`):
  - 7 scenarios demonstrating all policy checks with structured output
- **LangGraph adapter uses ACM.check()** — `_check_authorization()` now
  delegates to the unified policy engine instead of manual checks

---

## [0.3.0] — 2026-07-22 — CapForge SDK (Phase 3a)

> The project is rebranded from ``acm-py`` to **CapForge**. The protocol
> remains the Agent Capability Manifest (ACM). The Python SDK is completely
> restructured with a clean public API, private internals, and comprehensive
> tests.

### Added

- **CapForge SDK** (`capforge/` package) — replaces the old `acm/` package:
  - `from capforge import ACM, Capability, Constraints` — clean public API
  - `ACM.create(spiffe_id, sponsor, capabilities, ...)` — factory method
  - `ACM.load(source)` — load from file or dict
  - `manifest.save(path)` — save to file, returns JSON string
  - `manifest.sign(key)` — sign with Ed25519 key (key object or PEM path)
  - `manifest.verify(trusted_keys=...)` — temporal + crypto verification
  - `manifest.delegate(child_spiffe_id, capabilities, ...)` — create delegated ACM
  - `manifest.has_capability(resource, action)` — capability lookup
  - `manifest.get_capability(resource, action)` — detailed capability lookup
  - `manifest.is_valid()` / `manifest.is_expired()` — temporal checks
  - Property accessors: `spiffe_id`, `capabilities_list`, `constraints_obj`,
    `sponsor`, `issuer`, `expires_at`, `not_before`, `delegation_chain`,
    `signature`, `metadata`, `acm_version`, `agent_model`, `agent_provider`
- **Private internal modules** — all implementation details are prefixed with
  `_` to signal they are not part of the public API:
  - `capforge/_acm.py` — main ACM wrapper class
  - `capforge/_model.py` — Pydantic data models (public `Capability`,
    `Constraints`; internal `_ACMModel`, `_AgentInfo`)
  - `capforge/_crypto.py` — Ed25519 signing, verification, canonical JSON
  - `capforge/_validator.py` — temporal and delegation chain validation
  - `capforge/_delegation.py` — delegation scope narrowing logic
  - `capforge/_exceptions.py` — exception hierarchy (ACMError and subtypes)
- **Comprehensive test suite** (56 tests):
  - `test_acm.py` — 30 tests for the ACM class (create, load, save, sign,
    verify, delegate, capability lookup, temporal checks, structural validation)
  - `test_crypto.py` — 14 tests for crypto functions
  - `test_validator.py` — 5 tests for validation logic
  - `test_model.py` — 7 tests for Capability and Constraints models
- **Clean type safety** — mypy --strict passes on all 10 source files

### Changed

- **Project renamed** from `acm-py` to `capforge` (pip install `capforge`)
- **Package structure** — `acm/` -> `capforge/`, internal modules private
- **Public API** — from `ACM.model_validate()` / `sign_acm_dict()` etc.
  to `ACM.create()` / `.sign()` / `.verify()` / `.delegate()` / `.save()` /
  `ACM.load()`
- **CLI command** renamed from `acm` to `capforge`
- **Validator API** — from `ACMValidator().validate(acm)` to
  `_validator.validate(model)` (internal function)
- **pyproject.toml** — updated package name, URLs, entry points, keywords
- `acm/` package deleted — replaced by `capforge/`

### Removed

- Old `acm/` package (was `acm-py` on PyPI)
- Old `acm_py.egg-info/` build artifacts
- Old `tests/conftest.py` (fixtures were not used by new tests)

### Fixed

- `ACM.verify()` no longer returns `bool True` on success (void method that
  raises on failure — consistent with Pydantic/FastAPI patterns)
- `ACM.to_dict()` uses `model_dump()` directly instead of JSON round-trip
- CLI type annotation now correctly matches `ACM.verify()` signature
- Import of `ACMSignatureError` moved to top level (was duplicated in two methods)

### Security

- All cryptographic operations use Ed25519 with constant-time verification
- Signature verification requires explicit `trusted_keys` — no auto-discovery
- Canonical JSON excludes the `signature` field before signing
- Private keys held in memory only during signing operations

---

## [0.2.0] — 2026-07-22 — Cryptography & CLI Enhancement

> Phase 2 adds Ed25519 cryptographic signing, a production-grade Click-based
> CLI with 6 commands, delegation support, and comprehensive crypto tests.
> The protocol is now fully verifiable end-to-end: generate keys -> create and
> sign ACMs -> verify signatures -> delegate scope.

### Added

- **Ed25519 cryptographic module** (`acm/crypto.py`):
  - Key generation, PEM serialization, and loading with type-narrowed returns
  - Canonical JSON serialisation (sorted keys, compact, signature-field exclusion)
  - `sign()` / `verify()` for raw bytes, `sign_acm_dict()` / `verify_acm_dict()` for dict-level operations
  - `write_key_pair()` for PEM file output
  - `read_private_key()` / `read_public_key()` with explicit Ed25519 type checking
- **Click-based CLI** (`acm/cli/main.py`) — replaces Phase 1 manual `sys.argv` parsing:
  - `acm keygen` — Generate Ed25519 key pairs (`.pem` + `.pub`)
  - `acm create` — Create ACMs with all options
  - `acm verify` — Temporal + structural + cryptographic verification
  - `acm info` — Human-readable ACM inspection
  - `acm validate` — Temporal + structural validation without crypto
  - `acm delegate` — Delegated ACM creation with scope narrowing
- **Delegation logic** (`acm/cli/delegation.py`):
  - Child capability subset validation
  - Delegation chain construction
  - Optional child ACM signing
- **Crypto test suite** (`tests/test_crypto.py` — 14 tests)
- **Security policy** (`SECURITY.md`)
- **Contribution guide** (`CONTRIBUTING.md`)

### Changed

- CLI framework migrated from manual `sys.argv` parsing to **Click**
- `pyproject.toml`: added `cryptography>=42.0`, `click>=8.0`
- All `dict` type annotations conform to generic form (`dict[str, object]`)
- Key-loading functions use explicit `isinstance()` type narrowing

### Fixed

- Removed dead code: unused imports, unused functions, orphaned paths
- Test file paths now use `tmp_path` fixture instead of hard-coded `/tmp/`

### Security

- All signing uses Ed25519 with constant-time verification
- Private keys held in memory only during signing operations
- Canonical JSON excludes the `signature` field before signing

---

## [0.1.0] — 2026-07-22 — Foundation & Specification Design

> Phase 1 establishes the ACM protocol specification, Pydantic data models,
> JSON Schema, exception hierarchy, temporal validation, and a CLI skeleton.
> This is the foundational release — no cryptography yet.

### Added

- **Protocol specification** (`SPECIFICATION.md`, `SPEC.md`):
  - Complete ACM v1.0 document format with all required/optional fields
  - Identity model (SPIFFE ID for agents and issuers, email for human sponsors)
  - Capability expression model (resource:action pairs with optional constraints)
  - Delegation model (scope narrowing, chain construction)
  - Trust model (root keys, chain of custody, revocation considerations)
- **JSON Schema** (`spec/acm-schema.json` — Draft 2020-12)
- **Pydantic data models** (`acm/model.py`):
  - `ACM`, `AgentInfo`, `Capability`, `Constraints`
  - Temporal methods: `is_expired()`, `is_valid_now()`
- **Exception hierarchy** (`acm/exceptions.py`)
- **ACMValidator** (`acm/validator.py`)
- **CLI skeleton** (`acm/cli/main.py`)
- **Test suite** (25 tests)
- **Project infrastructure**: pyproject.toml, .gitignore, CI, LICENSE
- **Architecture documentation**: ARCHITECTURE.md, DECISIONS.md, ROADMAP.md

### Fixed

- Pydantic `field_validator` declaration used correct `@classmethod` pattern
- Timezone-aware datetime comparison in `is_expired()` and `is_valid_now()`

### Security

- SPIFFE ID format selected as identity standard (CNCF graduated)
- Ed25519 selected as signing algorithm (decision only — implementation in Phase 2)

---

## Version Comparison Links

[Unreleased]: https://github.com/shashank123r/capforge/compare/v0.4.1...HEAD
[0.4.1]: https://github.com/shashank123r/capforge/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/shashank123r/capforge/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/shashank123r/capforge/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/shashank123r/capforge/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/shashank123r/capforge/releases/tag/v0.1.0

---

*This project adheres to [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).*
