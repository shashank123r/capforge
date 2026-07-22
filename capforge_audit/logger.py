"""AuditLogger — production-ready audit logging for authorization decisions.

Provides a structured audit trail for every ``ACM.check()`` call.
Logging is **never** blocking and **never** changes authorization
behaviour — it is a pure observer.

Basic usage::

    from capforge_audit import AuditLogger, console_handler, json_handler

    logger = AuditLogger(
        handlers=[console_handler, json_handler("audit.json")],
    )

    decision = manifest.check(
        resource="database",
        action="read",
        logger=logger,
    )
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from capforge_audit.events import AuditEvent
from capforge_audit.formatters import format_console, format_json

# ── Handler Types ────────────────────────────────────────────────

Handler = Callable[[AuditEvent], None]
"""Type alias for an audit event handler.

A handler receives an ``AuditEvent`` and processes it (write to
console, file, logging, etc.). Handlers must never raise.
"""


# ── Built-in Handlers ───────────────────────────────────────────


def console_handler(event: AuditEvent) -> None:
    """Write a human-readable audit line to stdout.

    Uses ``format_console()`` for single-line, colour-coded output.
    """
    try:
        print(format_console(event))
    except Exception:
        pass  # never let logging crash the caller


def json_handler(path: str | Path) -> Handler:
    """Create a handler that appends JSON audit events to a file.

    Each event is a single JSON line (JSON Lines format).

    Parameters
    ----------
    path:
        Path to the audit log file. Will be created if it doesn't exist.
    """
    resolved = Path(path)

    def _handler(event: AuditEvent) -> None:
        try:
            with resolved.open("a") as f:
                f.write(format_json(event) + "\n")
        except Exception:
            pass  # never let logging crash the caller

    return _handler


def logging_handler(
    logger: logging.Logger | None = None,
    level: int = logging.INFO,
) -> Handler:
    """Create a handler that writes audit events via Python's logging module.

    Parameters
    ----------
    logger:
        The logger to use. Defaults to ``logging.getLogger(\"capforge_audit\")``.
    level:
        Log level for the event.
    """
    log = logger or logging.getLogger("capforge_audit")

    def _handler(event: AuditEvent) -> None:
        try:
            log.log(level, format_json(event))
        except Exception:
            pass  # never let logging crash the caller

    return _handler


# ── AuditLogger ──────────────────────────────────────────────────


@dataclass
class AuditLogger:
    """Structured audit logger for ACM authorization decisions.

    Collects ``AuditEvent`` records from ``ACM.check()`` and dispatches
    them to configured output handlers.

    Parameters
    ----------
    handlers:
        List of output handlers. Each is called synchronously for
        every audit event. Handlers must never raise.
    store_events:
        If True (default), events are also kept in-memory in
        ``self.events`` for programmatic inspection.
    """

    handlers: list[Handler] = field(default_factory=list)
    store_events: bool = True

    # In-memory event store for programmatic inspection
    events: list[AuditEvent] = field(default_factory=list, repr=False)

    def log(
        self,
        *,
        agent_spiffe_id: str,
        sponsor: str,
        resource: str | None = None,
        action: str | None = None,
        tool: str | None = None,
        allowed: bool = False,
        reason: str | None = None,
        failed_constraint: str | None = None,
        execution_time_ms: float = 0.0,
        remaining_budget: dict[str, float] | None = None,
        model: str | None = None,
        cost: float | None = None,
        session_cost: float | None = None,
        session_tokens: int | None = None,
        execution_seconds: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AuditEvent:
        """Create and dispatch an ``AuditEvent``.

        Parameters
        ----------
        agent_spiffe_id:
            SPIFFE ID of the agent making the request.
        sponsor:
            Human sponsor from the ACM manifest.
        resource:
            Resource being accessed.
        action:
            Action being performed.
        tool:
            Tool name (if any).
        allowed:
            Whether the action was authorized.
        reason:
            Human-readable explanation.
        failed_constraint:
            Which constraint was violated (if any).
        execution_time_ms:
            Evaluation time in milliseconds.
        remaining_budget:
            Remaining budget after the check.
        model:
            Model name checked.
        cost:
            Cost of this single action in USD.
        session_cost:
            Total session cost in USD.
        session_tokens:
            Total session tokens.
        execution_seconds:
            Execution time so far.
        metadata:
            Additional context.

        Returns
        -------
        AuditEvent
            The event that was created and dispatched.
        """
        event = AuditEvent(
            timestamp=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            agent_spiffe_id=agent_spiffe_id,
            sponsor=sponsor,
            resource=resource,
            action=action,
            tool=tool,
            allowed=allowed,
            reason=reason,
            failed_constraint=failed_constraint,
            execution_time_ms=execution_time_ms,
            remaining_budget=remaining_budget or {},
            model=model,
            cost=cost,
            session_cost=session_cost,
            session_tokens=session_tokens,
            execution_seconds=execution_seconds,
            metadata=metadata,
        )

        if self.store_events:
            self.events.append(event)

        for handler in self.handlers:
            try:
                handler(event)
            except Exception:
                pass  # never let logging crash the caller

        return event

    def clear(self) -> None:
        """Clear the in-memory event store."""
        self.events.clear()


def measure(
    logger: AuditLogger | None,
    agent_spiffe_id: str,
    sponsor: str,
    **kwargs: Any,
) -> Callable[[bool, str | None, str | None, dict[str, float] | None], AuditEvent | None]:
    """Context-manager helper that measures execution time and logs.

    This is the internal wiring between ``ACM.check()`` and the logger.
    Not intended for direct use.

    Usage::

        recorder = measure(logger, spiffe_id, sponsor, resource=..., action=...)
        decision = evaluator.check(...)
        recorder(decision.allowed, decision.reason, decision.failed_constraint, decision.remaining_budget)
    """
    start = time.perf_counter()

    def _record(
        allowed: bool,
        reason: str | None,
        failed_constraint: str | None,
        remaining_budget: dict[str, float] | None,
    ) -> AuditEvent | None:
        if logger is None:
            return None

        elapsed = (time.perf_counter() - start) * 1000.0
        return logger.log(
            agent_spiffe_id=agent_spiffe_id,
            sponsor=sponsor,
            resource=kwargs.get("resource"),
            action=kwargs.get("action"),
            tool=kwargs.get("tool"),
            allowed=allowed,
            reason=reason,
            failed_constraint=failed_constraint,
            execution_time_ms=elapsed,
            remaining_budget=remaining_budget,
            model=kwargs.get("model"),
            cost=kwargs.get("cost"),
            session_cost=kwargs.get("session_cost"),
            session_tokens=kwargs.get("session_tokens"),
            execution_seconds=kwargs.get("execution_seconds"),
            metadata=None,
        )

    return _record
