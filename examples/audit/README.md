# Audit Logging Examples

Demonstrates how to instrument CapForge's `ACM.check()` with structured audit logging.

## Overview

Every authorization decision can be logged to provide an observable audit trail.
The audit logger captures:

- **Who** — agent SPIFFE ID, human sponsor
- **What** — resource, action, tool
- **Outcome** — allowed/denied, reason, failed constraint
- **Context** — execution timing, remaining budget, model, cost, tokens

```
┌──────────────────┐     check() + logger     ┌──────────────────┐
│   ACM.check()    │ ───────────────────────►  │   AuditLogger    │
│                  │                           │                  │
│  ┌────────────┐  │    PolicyDecision         │  ┌────────────┐  │
│  │ Runtime    │  │ ──────────────────►       │  │ Console    │  │
│  │ Evaluator  │  │                           │  │ Handler    │  │
│  └────────────┘  │                           │  ├────────────┤  │
│         │        │                           │  │ JSON File  │  │
│         ▼        │                           │  │ Handler    │  │
│   PolicyDecision │                           │  ├────────────┤  │
│                  │                           │  │ Logging    │  │
└──────────────────┘                           │  │ Handler    │  │
                                               │  └────────────┘  │
                                               └──────────────────┘
```

**Key principle:** Logging never changes authorization behaviour. The decision is
computed first, then logged — never the reverse.

## Examples

| Example | Handler | Output |
|:--------|:--------|:-------|
| `console_logging.py` | `console_handler` | Single-line `[ACM ALLOW]` / `[ACM DENY]` to stdout |
| `json_logging.py` | `json_handler` | JSON Lines to `audit_log.jsonl` |
| `file_logging.py` | Custom `file_handler` | Formatted text to `audit_log.txt` |

## Usage

```bash
# Console logging
python examples/audit/console_logging.py

# JSON logging
python examples/audit/json_logging.py

# File logging
python examples/audit/file_logging.py
```

## Scenarios

Each example demonstrates:

1. **Authorized request** — `[ACM ALLOW]`
2. **Unauthorized request** — `[ACM DENY]` with `constraint=capability`
3. **Budget exceeded** — `[ACM DENY]` with `constraint=max_cost_per_session`
4. **Blocked tool** — `[ACM DENY]` with `constraint=disallowed_tools`

## Integration

```python
from capforge import ACM
from capforge_audit import AuditLogger, console_handler, json_handler

# Create logger with multiple outputs
logger = AuditLogger(handlers=[
    console_handler,                          # stdout
    json_handler("audit.jsonl"),              # JSON Lines file
])

# Pass logger to any check() call
result = manifest.check(
    resource="database",
    action="read",
    logger=logger,  # ← audit logging enabled
)
```

## See Also

- [CapForge README](../../README.md)
- [ARCHITECTURE.md](../../ARCHITECTURE.md)
