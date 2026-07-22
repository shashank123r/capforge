# Contributing

**acm-py — Agent Capability Manifest**

Thank you for your interest in contributing! ACM is a protocol-first open-source
project that aims to become a standard for AI agent authorization.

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
git clone https://github.com/acm-py/acm-py.git
cd acm-py
pip install -e ".[dev]"
```

This installs the package in development mode with all dev dependencies
(pytest, ruff, mypy, click).

### Verify Installation

```bash
acm --version
# → acm, version 0.1.0

pytest
# → 39 passed in 0.10s

ruff check .
# → All checks passed!

mypy acm/
# → Success: no issues found in 9 source files
```

---

## Project Structure

```
acm-py/
├── acm/                  # Python SDK package
│   ├── cli/              # CLI implementation
│   ├── crypto.py         # Ed25519 signing/verification
│   ├── model.py          # Pydantic data models
│   ├── validator.py      # Temporal + delegation validation
│   └── exceptions.py     # Exception hierarchy
├── tests/                # Test suite (pytest)
├── spec/                 # Protocol specification
│   ├── acm-schema.json   # JSON Schema
│   └── examples/         # Example ACM documents
├── SPEC.md               # Protocol specification (alias)
├── SPECIFICATION.md      # Protocol specification (canonical)
├── ARCHITECTURE.md       # Living architecture document
├── DECISIONS.md          # Architecture Decision Records
├── ROADMAP.md            # Phased milestones
├── CHANGELOG.md          # Version history
├── SECURITY.md           # Security policy
└── CONTRIBUTING.md       # This file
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
```

---

## Coding Standards

All code must satisfy:

- **Python 3.12+** — No compatibility with older versions
- **Type hints everywhere** — `mypy --strict` must pass
- **Ruff clean** — Run `ruff check .` before committing
- **No commented-out code** — Delete it
- **No duplicated logic** — Extract shared code into helpers
- **Clear exceptions** — Use `acm.exceptions` hierarchy
- **Meaningful docstrings** — Every public function and class
- **DRY + KISS + SOLID** — Prefer simplicity

### Pre-commit Checks

```bash
# Lint
ruff check .

# Type-check
mypy acm/

# Test
pytest

# Format
ruff format .
```

---

## Testing

- **Framework:** pytest
- **Location:** `tests/` directory
- **Coverage target:** >80% for core modules

### Writing Tests

- Place tests in the appropriate file in `tests/`
- Use fixtures from `tests/conftest.py` for common setup
- Test public API only (not private internals)
- Include edge cases: empty lists, expired dates, malformed input

```python
def test_something(self, valid_acm_dict: dict) -> None:
    acm = ACM.model_validate(valid_acm_dict)
    assert acm.is_valid_now()
```

---

## Documentation

Every significant change must update:

| Document | When to Update |
|:---------|:---------------|
| `README.md` | Every phase — rewrite from scratch |
| `CHANGELOG.md` | Every phase — add new entry |
| `ARCHITECTURE.md` | When module structure or data flow changes |
| `DECISIONS.md` | When an architectural decision is made |
| `ROADMAP.md` | When phase status changes |
| `SPECIFICATION.md` | When the protocol specification changes |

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

---

*This document was last updated for Phase 2 (2026-07-22).*
