"""CapForge Audit — Production-ready audit logging for authorization decisions.

Every ``ACM.check()`` call can optionally produce a structured
``AuditEvent`` that captures the full context: who requested what,
the outcome, timing, and all evaluation details.

Basic usage::

    from capforge_audit import AuditLogger, console_handler

    logger = AuditLogger(handlers=[console_handler])

    result = manifest.check(
        resource="database",
        action="read",
        logger=logger,
    )
"""

from __future__ import annotations

from capforge_audit.events import AuditEvent
from capforge_audit.formatters import format_console, format_event, format_json
from capforge_audit.logger import (
    AuditLogger,
    Handler,
    console_handler,
    json_handler,
    logging_handler,
    measure,
)

__all__: list[str] = [
    "AuditEvent",
    "AuditLogger",
    "Handler",
    "console_handler",
    "format_console",
    "format_event",
    "format_json",
    "json_handler",
    "logging_handler",
    "measure",
]
