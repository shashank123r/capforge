# Contributing

**CapForge — Agent Capability Manifest (ACM) SDK**

Thank you for your interest in contributing! CapForge is a protocol-first
open-source project that aims to become a standard for AI agent authorization.

---

## Table of Contents

1. [Code of Conduct](#code-of-conduct)
2. [Development Setup](#development-setup)
3. [Project Structure](#project-structure)
4. [Development Workflow](#development-workflow)
5. [Coding Standards](#coding-standards)
6. [Testing](#testing)
7. [Documentation](#documentation)
8. [Pull Request Process](#pull-request-process)
9. [Architecture Decision Records](#architecture-decision-records)
10. [Getting Help](#getting-help)

---

## Code of Conduct

This project follows an open, respectful, and inclusive conduct policy.
Harassment, discrimination, and personal attacks are not tolerated.

---

## Development Setup

### Prerequisites

- Python 3.12 or later
- `pip` (latest version recommended)

### Clone and Install

```bash
git clone https://github.com/shashank123r/capforge.git
cd capforge
pip install -e ".[dev]"
```

This installs the core `capforge` package in development mode with all dev
dependencies (pytest, ruff, mypy, click).

### Install the LangGraph Adapter (Optional)

If you're working on the LangGraph adapter or running adapter tests:

```bash
pip install -e ".[dev]" -e capforge_langgraph/
```

### Verify Installation

```bash
capforge --version
# → capforge, version 0.6.1 (or later)

pytest
# → 216 passed in 0.10s

ruff check .
# → All checks passed!

mypy .
# → Success: no issues found in 72 source files
```

---

## Project Structure

```
capforge/                       # Core SDK package (zero framework deps)
├── __init__.py                 # Public API: ACM, Capability, Constraints
├── _acm.py                     # Main ACM class
├── _model.py                   # Pydantic data models
├── _crypto.py                  # Ed25519 signing/verification
├── _policy.py                  # Runtime policy engine
├── _validator.py               # Temporal + delegation validation
├── _delegation.py              # Delegation scope narrowing
├── _exceptions.py              # Exception hierarchy
├── _version.py                 # Package version (dynamic)
├── py.typed                    # PEP 561 type marker
└── cli/
    ├── __init__.py
    └── main.py                 # Click CLI (6 commands)

tests/                          # 216 tests
├── test_acm.py                 # 30 tests
├── test_crypto.py              # 14 tests
├── test_policy.py              # 34 tests
├── test_langgraph_adapter.py   # 10 tests
├── test_model.py               # 7 tests
├── test_version.py             # 3 tests
├── test_validator.py           # 5 tests
├── test_mcp.py                 # 22 tests
├── test_audit.py               # 34 tests
├── test_remote.py              # 24 tests
└── test_server.py              # 33 tests

capforge_langgraph/             # LangGraph adapter (separate package)
├── __init__.py
├── _tool_wrapper.py
└── pyproject.toml

capforge_mcp/                   # MCP adapter (separate package)
├── __init__.py
├── _tool_wrapper.py
├── _exceptions.py
└── pyproject.toml

capforge_audit/                 # Audit logging adapter
├── __init__.py
├── events.py
├── formatters.py
├── logger.py
└── pyproject.toml

capforge_remote/                # Remote policy distribution
├── __init__.py
├── client.py
├── cache.py
├── fetcher.py
├── exceptions.py
└── pyproject.toml

capforge_server/                # Policy server (REST API)
├── __init__.py
├── app.py
├── auth.py
├── exceptions.py
├── models.py
├── routes.py
├── storage.py
└── pyproject.toml

examples/                       # Production showcase
├── langgraph/
├── crewai/
├── fastapi/
├── openai_agents/
├── mcp/
├── audit/
├── remote/
├── policy_server/
├── cli/
├── github_actions/
└── policy/

spec/
├── acm-schema.json             # JSON Schema (Draft 2020-12)
└── examples/
    ├── valid-acm.json
    ├── minimal-acm.json
    └── expired-acm.json

benchmarks/
└── acm_benchmarks.py
```

---

## Development Workflow

The project follows a **phase-based development process**:

1. **Design** — Propose changes via an ADR (see [DECISIONS.md](DECISIONS.md))
2. **Review** — Discuss the ADR with maintainers
3. **Implement** — Write code following the standards below
4. **Test** — Ensure all existing tests pass; add new tests
5. **Document** — Update all affected documentation
6. **Submit** — Open a pull request

### Branch Naming

```
feature/<short-description>    # New features
fix/<short-description>        # Bug fixes
doc/<short-description>        # Documentation changes
adr/<adr-number>               # Architecture Decision Records
```

---

## Coding Standards

All code must satisfy:

- **Python 3.12+** — No compatibility with older versions
- **Type hints everywhere** — `mypy --strict` must pass
- **Ruff clean** — Run `ruff check .` before committing
- **No commented-out code** — Delete it
- **No duplicated logic** — Extract shared code into helpers
- **Clear exceptions** — Use `capforge._exceptions` hierarchy
- **Meaningful docstrings** — Every public function and class
- **DRY + KISS + SOLID** — Prefer simplicity

### Pre-commit Checks

```bash
# Lint
ruff check .

# Type-check
mypy capforge/

# Test all (core + adapter)
pip install -e ".[dev]" -e capforge_langgraph/
pytest

# Format
ruff format .
```

---

## Testing

- **Framework:** pytest
- **Location:** `tests/` directory

### Writing Tests

- Place tests in the appropriate file in `tests/`
- Use fixtures from `tests/conftest.py` for common setup
- Test public API only (not private internals)
- Include edge cases: empty lists, expired dates, malformed input

```python
def test_authorized_action(valid_manifest) -> None:
    result = valid_manifest.check(resource="kb", action="read")
    assert result.allowed is True
```

### Running Tests

```bash
# Core tests only
pip install -e ".[dev]"
pytest tests/ --ignore=tests/test_langgraph_adapter.py

# All tests (including LangGraph adapter)
pip install -e ".[dev]" -e capforge_langgraph/
pytest
```

---

## Documentation

Every significant change must update:

| Document | When to Update |
|:---------|:---------------|
| `README.md` | Every phase — rewrite from scratch |
| `CHANGELOG.md` | Every phase — add new entry under Unreleased |
| `ARCHITECTURE.md` | When module structure or data flow changes |
| `DECISIONS.md` | When an architectural decision is made |
| `ROADMAP.md` | When phase status changes |
| `SPECIFICATION.md` | When the protocol specification changes |
| `SECURITY.md` | When security-relevant code changes |

**Critical rule:** Never describe functionality that doesn't exist yet.
Only document what is actually implemented.

---

## Pull Request Process

1. Ensure all pre-commit checks pass (ruff, mypy, pytest)
2. Update all affected documentation
3. Add or update tests
4. Open a pull request with a clear title and description
5. Reference any related ADRs or issues
6. Wait for review by a maintainer

---

## Architecture Decision Records

Significant architectural decisions are documented as ADRs in
[DECISIONS.md](DECISIONS.md). Before making a major change:

1. Propose an ADR by opening an issue with the ADR format
2. Discuss with maintainers
3. Once accepted, implement the change referencing the ADR number

---

## Getting Help

- **GitHub Issues:** Bug reports, feature requests
- **GitHub Discussions:** Questions, ideas
- **Specification:** [SPECIFICATION.md](SPECIFICATION.md)
- **Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md)
- **Roadmap:** [ROADMAP.md](ROADMAP.md)

---

*This document was last updated for v0.6.1 (2026-07-23).*
