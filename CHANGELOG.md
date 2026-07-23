# Changelog

All notable changes to the **CapForge** project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---



## [Unreleased]

### Fixed

- **Subpackage version constraints** — Resolved dependency resolution conflict
  where `capforge-mcp==0.6.1` required `capforge>=0.6.1` but the root package
  was still at `0.6.0` on PyPI. Updated all four subpackages that still
  declared `capforge>=0.4` to `capforge>=0.6.1`:
  - `capforge_langgraph/pyproject.toml`
  - `capforge_server/pyproject.toml`
  - `capforge_remote/pyproject.toml`
  - `capforge_audit/pyproject.toml`
  
  All 6 editable installs resolve without conflicts:
  `pip install -e . -e capforge_langgraph/ -e capforge_mcp/ -e capforge_server/ -e capforge_audit/ -e capforge_remote/` ✅

### Changed

- **`README.md`** — Completely rewritten for Phase 11 (Developer Experience):
  - 30-second Quick Start with copy-paste runnable MCP example near the top
  - "The Problem" section explaining MCP's authorization gap with architecture diagram
  - Feature table covering all 10+ capabilities
  - shields.io badges for PyPI version, Python versions, license, CI, Ruff, Mypy
  - Compact project structure showing only key directories
  - Framework Integrations table with per-framework example directory links
  - "Why CapForge" comparison table (without vs with)
  - Installation section documenting both `capforge` and `capforge-mcp`
  - Walkthrough sections for create/sign, load/verify/check, delegate
  - Key generation step (`capforge keygen`) added before `manifest.sign()`
  - Consistent vertical arrow format in architecture diagrams
  - Concise, professional tone matching FastAPI/Pydantic quality

### Added

- **`capforge_mcp/py.typed`** — PEP 561 typed package marker for proper
  type-checking support when installed from PyPI.
- **`capforge_mcp/README.md`** — Standalone package README with installation,
  quick start, API table, and dependency information for PyPI listing.

### Fixed

- **`capforge-mcp` packaging** — Fixed empty wheel bug where `python -m build`
  produced a wheel containing only `.dist-info/` metadata with zero Python
  source files. After `pip install capforge-mcp`, any import of the package
  failed with `ModuleNotFoundError: No module named 'capforge_mcp'`.

  **Root cause:** The flat layout (`__init__.py` alongside `pyproject.toml`)
  meant setuptools found zero packages during wheel building. The editable
  install (`pip install -e`) worked because setuptools' PEP 660 import hooks
  map package names directly to source directories regardless of layout, but
  the binary wheel requires proper package discovery.

  **Fix:** Restructured to the **src layout**:
  ```
  capforge_mcp/
      pyproject.toml
      README.md
      src/
          capforge_mcp/
              __init__.py
              _tool_wrapper.py
              _exceptions.py
              py.typed
  ```
  `[tool.setuptools.packages.find]` updated with `where = ["src"]`
  to discover packages under the `src/` directory.

- **GitHub Actions CI** — Fixed `pytest` import failure caused by the src
  layout directory name (`capforge_mcp/`) matching the Python package name
  (`capforge_mcp`). When running `pytest` (not `python -m pytest`) from the
  project root, the outer project directory creates a namespace package that
  shadows the installed package. Changed CI command from `pytest` to
  `python -m pytest` to use the correct Python import hooks.

### Changed

- **`capforge_mcp/pyproject.toml`** — Updated dependency bound from
  `capforge>=0.4` to `capforge>=0.6.1` (current release). Added
  `[project.urls]` section with Homepage, Repository, and Specification
  links. Added `[tool.setuptools.package-data]` for `py.typed` inclusion.
  Changed `[tool.setuptools.packages.find]` to use `where = ["src"]`.
- **`.github/workflows/ci.yml`** — Changed `pytest` to `python -m pytest`
  to ensure correct import resolution with src-layout packages.
- **`examples/mcp/requirements.txt`** — Updated dependency bounds to
  `capforge>=0.6.1` and `capforge-mcp>=0.6.1`.

### Packaging

- **`capforge-mcp`** — Package is now ready for PyPI publication:
  - `python -m build` ✅ (wheel + sdist)
  - `twine check dist/*` ✅
  - Wheel contents: `capforge_mcp/__init__.py`, `_tool_wrapper.py`,
    `_exceptions.py`, `py.typed` ✅
  - Fresh virtual environment: `pip install capforge_mcp-0.6.1-py3-none-any.whl`
    → `from capforge_mcp import ACMProtectedMCP, acm_protected, MCPPermissionError` ✅
  - Editable install + full test suite: `python -m pytest` — 221 passed ✅
  - No SDK API changes. No protocol changes.

---

## [0.6.1] — 2026-07-23 — Packaging Fix & CI Stabilization

> Bugfix release: fixes the PyPI packaging bug where the `click` runtime
> dependency was omitted from core dependencies, and stabilizes the CI
> pipeline for a clean machine.

### Fixed

- **GitHub Actions CI** — Fixed `ModuleNotFoundError: No module named 'mcp'`
  and `No module named 'fastapi'` during test collection. The CI workflow was
  only installing `capforge` core and `capforge_langgraph/`, missing the other
  four subpackages. Now installs all 5 subpackages in editable mode:
  `capforge_langgraph/`, `capforge_mcp/`, `capforge_server/`,
  `capforge_audit/`, `capforge_remote/`.
- **GitHub Actions CI** — Fixed `mypy capforge/` scope by changing it to
  `mypy .` to match the Phase 9.1 stabilization (all 72 source files), ensuring
  coverage of adapter packages alongside core.
- **CLI runtime dependency** — Fixed `ModuleNotFoundError: No module named 'click'`
  when executing any `capforge` CLI command after `pip install capforge`. The
  `click>=8.0` dependency was listed only under `[project.optional-dependencies]`
  (both `cli` and `dev` groups) but omitted from core `[project.dependencies]`.
  The console entry point `capforge = capforge.cli.main:cli` was installed, but
  the runtime `import click` silently failed. Moved `click>=8.0` into core
  dependencies so a fresh `pip install capforge` installs everything required
  to run all CLI commands.

### Added

- **`tests/test_packaging.py`** — 5 packaging regression tests that verify CLI
  entry points load without `ModuleNotFoundError`:
  - `test_cli_group_imports` — `cli` callable imports without error
  - `test_every_command_imports` — all 6 subcommand functions are importable
  - `test_cli_invocation_help` — `capforge --help` runs via `CliRunner`
  - `test_each_subcommand_help` — each subcommand `--help` runs successfully
  - `test_cli_shows_version` — `capforge --version` displays installed version

### Removed

- **`pyproject.toml`** — Removed `[ci]` extras group that referenced
  subpackages not yet published to PyPI (`capforge-langgraph`, `capforge-mcp`,
  `capforge-server`, `capforge-audit`, `capforge-remote`). CI installs them
  via local `-e` paths instead.

---

## [0.6.0] — 2026-07-23 — Repository Stabilization & Ecosystem

> The repository reaches production quality: 216 tests, 0 ruff violations,
> 0 mypy errors across all 72 source files, and new ecosystem integrations
> for MCP, audit logging, remote policy distribution, and a centralized
> Policy Server.

### Added

- **Policy Server** (`capforge_server/`) — Centralized REST API server for
  managing Agent Capability Manifests with CRUD, signing, key rotation,
  revocation, versioning, audit logging, and Prometheus metrics.

  **Public API:**

  - ``create_app(database_url, bearer_token, sign_key_path, ...)`` — FastAPI
    app factory with configurable database, authentication, and signing.
    Returns a fully configured ``FastAPI`` instance.
  - ``ServerConfig`` — ``pydantic-settings`` configuration loaded from
    environment variables with ``CAPFORGE_`` prefix

  **REST API endpoints:**

  | Method | Path | Description |
  |--------|------|-------------|
  | `GET` | `/` | Server info |
  | `GET` | `/health` | Health check |
  | `GET` | `/metrics` | Prometheus metrics |
  | `POST` | `/acm` | Create ACM |
  | `GET` | `/acm` | List/search ACMs |
  | `GET` | `/acm/{id}` | Get ACM |
  | `PUT` | `/acm/{id}` | Update ACM |
  | `DELETE` | `/acm/{id}` | Delete ACM |
  | `POST` | `/acm/{id}/sign` | Sign ACM |
  | `POST` | `/acm/{id}/revoke` | Revoke ACM |
  | `GET` | `/acm/{id}/versions` | Version history |
  | `GET` | `/keys` | List signing keys |
  | `POST` | `/keys/rotate` | Rotate keys |
  | `GET` | `/audit` | Audit log |

  **Features:**

  - **Persistence**: SQLAlchemy-based storage with abstract repository
    pattern (``ACMRepository``, ``SigningKeyRepository``,
    ``AuditLogRepository``). SQLite with WAL mode by default, easy migration
    to PostgreSQL by changing the connection URL.
  - **Signing**: Ed25519 key management with ``SigningManager`` — key
    generation, ACM signing, public key export, key rotation with automatic
    deactivation of old keys.
  - **Versioning**: Every ACM update creates a version snapshot in
    ``acm_manifest_versions`` table. Full history retrievable via
    ``GET /acm/{id}/versions``.
  - **Revocation**: ACM manifests can be revoked. List endpoint supports
    filtering by ``include_revoked``.
  - **Authentication**: Bearer token and optional API key support via
    ``AuthDependency`` FastAPI dependency.
  - **Metrics**: Prometheus-formatted text at ``GET /metrics`` with gauges
    for total/active/revoked ACMs, signing keys, audit entries, and uptime.
  - **Audit logging**: All mutating operations (create, update, delete, sign,
    revoke, key rotate) are automatically logged to the ``audit_logs`` table.

  **Dependencies:** ``capforge>=0.4``, ``fastapi>=0.110``,
  ``uvicorn[standard]>=0.29``, ``pydantic``, ``pydantic-settings``,
  ``sqlalchemy>=2.0``

  **Package:** ``pip install capforge-server``

- **Policy Server tests** (`tests/test_server.py` — 33 tests across 10 test
  classes):
  - ``TestHealth`` (3 tests) — Root endpoint, health check, health without auth
  - ``TestAuthentication`` (3 tests) — Missing auth, invalid bearer, valid auth
  - ``TestACMCrud`` (8 tests) — Create, duplicate, get, not found, update,
    delete, list, search, invalid manifest
  - ``TestSigning`` (3 tests) — Sign ACM, sign nonexistent, signature persists
  - ``TestRevocation`` (3 tests) — Revoke, revoke nonexistent, list excludes
    revoked
  - ``TestVersions`` (1 test) — Version history after multiple updates
  - ``TestKeyManagement`` (3 tests) — List keys, rotate key, rotate creates
    new active
  - ``TestAuditLog`` (2 tests) — Create generates audit, audit pagination
  - ``TestMetrics`` (2 tests) — Prometheus format, metrics reflect state
  - ``TestAPIContract`` (3 tests) — 404 format, 422 format, CORS headers
  - ``TestIntegration`` (1 test) — Full workflow: create → get → sign →
    verify → revoke → delete → audit trail

- **Policy Server examples** (`examples/policy_server/`):
  - ``server.py`` — Startup script with environment variable overrides
  - ``client.py`` — Full demo client demonstrating all 16 API steps
  - ``demo.sh`` — Automated demo: start server, run client, cleanup
  - ``Dockerfile`` — Docker image for production deployment
  - ``docker-compose.yml`` — Docker Compose with persistent volume
  - ``README.md`` — Documentation with endpoint table, architecture diagram
  - ``requirements.txt`` — Example dependencies

- **Audit logging system** (`capforge_audit/`) — Production-ready structured
  audit logging for every ``ACM.check()`` call. Logging is a pure observer
  that never changes authorization behaviour.

  **Public API:**

  - ``AuditLogger(handlers=[...], store_events=True)`` — Structured audit
    logger that dispatches ``AuditEvent`` records to configured handlers
  - ``AuditEvent`` — Dataclass with 17 fields: timestamp, agent_spiffe_id,
    sponsor, resource, action, tool, allowed, reason, failed_constraint,
    execution_time_ms, remaining_budget, model, cost, session_cost,
    session_tokens, execution_seconds, metadata
  - ``console_handler`` — Built-in handler: single-line ``[ACM ALLOW]`` /
    ``[ACM DENY]`` output to stdout
  - ``json_handler(path)`` — Built-in handler: JSON Lines append to file
  - ``logging_handler(logger, level)`` — Built-in handler: Python logging
    module integration
  - ``format_console(event)`` / ``format_json(event)`` / ``format_event(event)``
    — Formatters for human-readable or machine-parseable output

  **Integration with ``ACM.check()``::**

      from capforge_audit import AuditLogger, console_handler, json_handler

      logger = AuditLogger(handlers=[
          console_handler,
          json_handler("audit.jsonl"),
      ])

      result = manifest.check(resource="email", action="send", logger=logger)

  **Package:** ``pip install capforge-audit`` (depends on ``capforge>=0.4``).
  The core SDK uses a deferred import — if ``capforge-audit`` isn't installed,
  the ``logger`` parameter is silently ignored. See ``capforge_audit/pyproject.toml``.

- **Audit tests** (`tests/test_audit.py` — 34 tests across 7 test classes):
  - ``TestAuditEvent`` (2 tests) — Default values, all fields
  - ``TestAuditLogger`` (8 tests) — Log, store, clear, disable store, handlers
  - ``TestFormatters`` (5 tests) — Console allow/deny, JSON, block format
  - ``TestBuiltInHandlers`` (5 tests) — Console, JSON file, append, logging
  - ``TestACMCheckWithAudit`` (10 tests) — Authorized, unauthorized, budget,
    blocked tool, timing, decision unchanged, optional, expired, cost/tokens
  - ``TestMeasureHelper`` (2 tests) — No-op recorder, event return
  - ``TestIntegrationWithConsole`` / ``TestIntegrationWithJSON`` (2 tests)

- **Audit examples** (`examples/audit/`):
  - ``console_logging.py`` — Console output with authorized/unauthorized/
    budget/blocked scenarios
  - ``json_logging.py`` — JSON Lines file output with near-budget/budget
    exceeded scenarios
  - ``file_logging.py`` — Custom file handler example
  - ``README.md`` — Architecture diagram, scenario table, integration guide
  - ``requirements.txt`` — Example dependencies

- **`ACM.check(logger=...)`** — New optional keyword-only ``logger`` parameter
  on the public API. If provided, the decision and all evaluation context are
  logged. Logging never changes the authorization result.

- **`capforge/_policy.py` — `_make_recorder()`** — Internal method that creates
  a no-op or audit recorder function. Uses deferred import of ``capforge_audit``
  to keep the core SDK dependency-free.

- **Remote Policy Distribution** (`capforge_remote/`) — Fetch, cache, verify,
  and refresh ACM manifests from remote HTTP servers. Enables centrally managed
  capability manifests for distributed AI systems.

  **Public API:**

  - ``ACM.fetch(url, *, trusted_keys, no_cache, verify)`` — Class method that
    fetches an ACM manifest from a remote HTTP URL with automatic caching,
    signature verification, and ETag-based conditional requests
  - ``ACM.fetch_async(url, *, trusted_keys, no_cache, verify)`` — Async variant
  - ``manifest.refresh()`` — Re-fetch from the source URL
  - ``manifest.invalidate()`` — Clear the cached version
  - ``RemoteClient(fetcher, cache, trusted_keys)`` — Low-level client with
    ``fetch()``, ``fetch_async()``, ``refresh()``, and ``invalidate()``

  **Caching features:**

  - ``ManifestCache`` — In-memory cache with configurable TTL, ETag/Last-Modified
    tracking, grace period (stale-while-revalidate), and automatic cleanup
  - Conditional HTTP requests with ``If-None-Match`` (ETag) and
    ``If-Modified-Since`` (Last-Modified) headers
  - Offline fallback: serves cached manifests when network is unavailable

  **HTTP features:**

  - ``ACMFetcher`` — Configurable timeout, max retries with exponential backoff,
    User-Agent, and conditional request headers
  - Async support via ``asyncio.to_thread``
  - 304 Not Modified responses handled transparently

  **Package:** ``pip install capforge-remote`` (depends on ``capforge>=0.4``).
  The core SDK uses deferred imports — if ``capforge-remote`` isn't installed,
  ``ACM.fetch()`` raises a helpful ``ImportError``.

- **Remote tests** (`tests/test_remote.py` — 24 tests across 5 test classes):
  - ``TestManifestCache`` (10 tests) — Set/get, expiry, invalidation, ETag,
    Last-Modified, size, cleanup
  - ``TestRemoteClient`` (9 tests) — Fetch, cache, 304, offline fallback,
    signature verification, invalid signature, refresh, invalidate
  - ``TestACMFetcher`` (2 tests) — Retry on transient failure, exhausted retries
  - ``TestExceptions`` (2 tests) — Exception hierarchy, HTTP error status code
  - ``TestACMFetchIntegration`` (1 test) — ``ACM.fetch()`` deferred import

- **Remote examples** (`examples/remote/`):
  - ``server.py`` — ACM policy server with ETag support (``http.server``)
  - ``client.py`` — Client that fetches, caches, and uses a remote ACM
  - ``demo.sh`` — Automated demo starting server + running client
  - ``README.md`` — Architecture diagram, API reference, security notes

- **MCP (Model Context Protocol) adapter** (`capforge_mcp/`) — A new integration
  package that authorizes MCP tool execution against an Agent Capability
  Manifest. Every tool invocation passes through ``ACM.check()`` before the
  tool is executed.

  **Public API:**

  - ``acm_protected(acm, resource, action, **constraints)`` — Decorator that
    wraps any MCP tool function with ACM authorization. Preserves function
    metadata (name, docstring, annotations) via ``functools.wraps`` for
    ``@mcp.tool()`` schema introspection. Accepts optional runtime parameters:
    ``cost``, ``session_cost``, ``session_tokens``, ``model``,
    ``execution_seconds``.
  - ``ACMProtectedMCP(name, acm)`` — ``FastMCP`` wrapper that provides
    ACM-protected tool registration. Supports ``.tool(resource, action)``,
    ``.resource()``, ``.prompt()``, and ``.run()`` methods.
  - ``MCPPermissionError(result, tool_name)`` — Exception with structured
    error data via ``.to_mcp_error`` property (code -32000, data.tool,
    data.constraint, data.reason, data.remaining_budget).

  **Package:** ``pip install capforge-mcp`` (depends on ``capforge>=0.4``,
  ``mcp>=1.28,<2``). See ``capforge_mcp/pyproject.toml``.

- **MCP tests** (`tests/test_mcp.py` — 22 tests across 4 test classes):
  - ``TestACMProtectedDecorator`` (9 tests) — Decorator behavior: authorized
    execution, unauthorized denial, expired ACM, function metadata preservation,
    budget enforcement, blocked tools, custom tool names, structured error data,
    ``@mcp.tool()`` stacking
  - ``TestACMProtectedMCP`` (8 tests) — ``ACMProtectedMCP`` behavior: tool
    registration, unauthorized denial, FastMCP method delegation (resource),
    mixed multi-tool authorization, metadata preservation, ``.run()``
    delegation, ``__getattr__`` delegation
  - ``TestMCPIntegration`` (5 tests) — End-to-end scenarios: authorized
    request, unauthorized request, expired manifest, blocked tool, budget
    exceeded
  - ``TestMCPPermissionError`` (1 test) — Error class behavior

- **MCP example** (`examples/mcp/`):
  - ``server.py`` — Complete MCP server with 5 ACM-protected tools:
    ``send_email`` (email:send), ``query_database`` (database:read),
    ``write_database`` (database:write), ``get_weather`` (weather:read),
    ``delete_user`` (user_management:delete). Each tool calls
    ``ACM.check()`` before execution.
  - ``manifest.json`` — Signed ACM manifest authorizing 5 capabilities
    with constraints (cost, tokens, models, blocked tools)
  - ``demo.sh`` — Automated demo script testing authorized/unauthorized/budget
    scenarios
  - ``README.md`` — Architecture diagram, tool reference, scenario table
  - ``requirements.txt`` — Example dependencies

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

[Unreleased]: https://github.com/shashank123r/capforge/compare/v0.6.1...HEAD
[0.6.1]: https://github.com/shashank123r/capforge/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/shashank123r/capforge/compare/v0.4.1...v0.6.0
[0.4.1]: https://github.com/shashank123r/capforge/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/shashank123r/capforge/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/shashank123r/capforge/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/shashank123r/capforge/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/shashank123r/capforge/releases/tag/v0.1.0

---

*This project adheres to [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).*
