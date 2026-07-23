"""Tests for the CapForge audit logging system."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from unittest import mock

import pytest

from capforge import ACM, Capability, Constraints
from capforge_audit import (
    AuditEvent,
    AuditLogger,
    console_handler,
    format_console,
    format_event,
    format_json,
    json_handler,
    logging_handler,
)
from capforge_audit.logger import measure as _measure

# ── Fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def valid_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[
            Capability(resource="kb", action="read"),
            Capability(resource="email", action="send"),
        ],
        ttl=3600,
    )


@pytest.fixture
def constrained_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[Capability(resource="email", action="send")],
        constraints=Constraints(
            max_cost_per_session=0.05,
            max_tokens_per_session=1000,
            disallowed_tools=["send_spam"],
        ),
        ttl=3600,
    )


@pytest.fixture
def expired_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[Capability(resource="kb", action="read")],
        ttl=1,
    )


@pytest.fixture
def audit_logger() -> AuditLogger:
    return AuditLogger(store_events=True)


# ── AuditEvent Tests ─────────────────────────────────────────────


class TestAuditEvent:
    """Tests for the AuditEvent dataclass."""

    def test_default_values(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z", agent_spiffe_id="spiffe://test", sponsor="dev"
        )
        assert event.timestamp == "2026-01-01T00:00:00Z"
        assert event.agent_spiffe_id == "spiffe://test"
        assert event.sponsor == "dev"
        assert event.allowed is False
        assert event.resource is None
        assert event.action is None
        assert event.tool is None
        assert event.execution_time_ms == 0.0

    def test_all_fields(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="admin",
            resource="email",
            action="send",
            tool="send_email",
            allowed=True,
            reason="Action authorized",
            failed_constraint=None,
            execution_time_ms=0.52,
            remaining_budget={"cost": 0.03, "tokens": 500},
            model="gpt-5",
            cost=0.02,
            session_cost=0.10,
            session_tokens=500,
            execution_seconds=1.5,
            metadata={"env": "prod"},
        )
        assert event.allowed is True
        assert event.remaining_budget["cost"] == 0.03
        assert event.metadata == {"env": "prod"}


# ── AuditLogger Tests ────────────────────────────────────────────


class TestAuditLogger:
    """Tests for the AuditLogger class."""

    def test_log_creates_event(self, audit_logger: AuditLogger) -> None:
        event = audit_logger.log(
            agent_spiffe_id="spiffe://test",
            sponsor="dev",
            resource="kb",
            action="read",
            allowed=True,
        )
        assert isinstance(event, AuditEvent)
        assert event.allowed is True
        assert event.agent_spiffe_id == "spiffe://test"

    def test_log_stores_event(self, audit_logger: AuditLogger) -> None:
        audit_logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=True)
        assert len(audit_logger.events) == 1
        assert audit_logger.events[0].allowed is True

    def test_log_multiple_events(self, audit_logger: AuditLogger) -> None:
        audit_logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=True)
        audit_logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=False)
        assert len(audit_logger.events) == 2

    def test_clear_events(self, audit_logger: AuditLogger) -> None:
        audit_logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=True)
        audit_logger.clear()
        assert len(audit_logger.events) == 0

    def test_disable_store(self) -> None:
        logger = AuditLogger(store_events=False)
        logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=True)
        assert len(logger.events) == 0

    def test_handler_called(self) -> None:
        handler = mock.MagicMock()
        logger = AuditLogger(handlers=[handler])
        logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=True)
        handler.assert_called_once()
        assert isinstance(handler.call_args[0][0], AuditEvent)

    def test_handler_exception_does_not_crash(self) -> None:
        def bad_handler(_event: AuditEvent) -> None:
            raise RuntimeError("handler crash")

        logger = AuditLogger(handlers=[bad_handler])
        # Should not raise
        event = logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=True)
        assert isinstance(event, AuditEvent)

    def test_multiple_handlers(self) -> None:
        handler1 = mock.MagicMock()
        handler2 = mock.MagicMock()
        logger = AuditLogger(handlers=[handler1, handler2])
        logger.log(agent_spiffe_id="spiffe://test", sponsor="dev", allowed=True)
        handler1.assert_called_once()
        handler2.assert_called_once()


# ── Formatter Tests ──────────────────────────────────────────────


class TestFormatters:
    """Tests for audit event formatters."""

    def test_format_console_allow(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            resource="kb",
            action="read",
            allowed=True,
            execution_time_ms=0.51,
        )
        output = format_console(event)
        assert "[ACM ALLOW]" in output
        assert "agent=spiffe://test/bot" in output
        assert "resource=kb" in output
        assert "action=read" in output
        assert "took=0.51ms" in output

    def test_format_console_deny(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            resource="admin",
            action="shutdown",
            allowed=False,
            failed_constraint="capability",
            reason="Capability 'admin:shutdown' is not authorized",
            execution_time_ms=0.13,
        )
        output = format_console(event)
        assert "[ACM DENY]" in output
        assert "constraint=capability" in output
        assert "reason=Capability" in output

    def test_format_json(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            resource="kb",
            action="read",
            allowed=True,
            execution_time_ms=0.51,
            remaining_budget={"cost": 0.03},
        )
        output = format_json(event)
        data = json.loads(output)
        assert data["type"] == "acm_authorization"
        assert data["allowed"] is True
        assert data["resource"] == "kb"
        assert data["action"] == "read"
        assert data["remaining_budget"]["cost"] == 0.03

    def test_format_json_deny(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            resource="admin",
            action="shutdown",
            allowed=False,
            failed_constraint="capability",
            reason="Not authorized",
            execution_time_ms=0.13,
        )
        output = format_json(event)
        data = json.loads(output)
        assert data["allowed"] is False
        assert data["failed_constraint"] == "capability"
        assert data["reason"] == "Not authorized"

    def test_format_event_block(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            resource="kb",
            action="read",
            allowed=True,
            execution_time_ms=0.51,
        )
        output = format_event(event)
        assert "ACM Authorization" in output
        assert "spiffe://test/bot" in output
        assert "True" in output


# ── Built-in Handler Tests ───────────────────────────────────────


class TestBuiltInHandlers:
    """Tests for the built-in handlers (console, JSON, logging)."""

    def test_console_handler_writes_to_stdout(self) -> None:
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            resource="kb",
            action="read",
            allowed=True,
            execution_time_ms=0.51,
        )
        with mock.patch("builtins.print") as mock_print:
            console_handler(event)
            mock_print.assert_called_once()

    def test_json_handler_writes_to_file(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.jsonl"
        handler = json_handler(log_file)
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            allowed=True,
            execution_time_ms=0.5,
        )
        handler(event)
        content = log_file.read_text()
        assert "spiffe://test/bot" in content
        assert "acm_authorization" in content

    def test_json_handler_appends(self, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.jsonl"
        handler = json_handler(log_file)
        e1 = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://a",
            sponsor="dev",
            allowed=True,
            execution_time_ms=0.5,
        )
        e2 = AuditEvent(
            timestamp="2026-01-01T00:00:01Z",
            agent_spiffe_id="spiffe://b",
            sponsor="dev",
            allowed=False,
            execution_time_ms=0.3,
        )
        handler(e1)
        handler(e2)
        lines = log_file.read_text().strip().split("\n")
        assert len(lines) == 2

    def test_logging_handler(self) -> None:
        log = logging.getLogger("test_audit")
        log.setLevel(logging.DEBUG)
        handler = logging_handler(logger=log, level=logging.WARNING)
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test/bot",
            sponsor="dev",
            allowed=False,
            execution_time_ms=0.3,
        )
        with mock.patch.object(log, "log") as mock_log:
            handler(event)
            mock_log.assert_called_once_with(logging.WARNING, mock.ANY)

    def test_json_handler_exception_does_not_crash(self, tmp_path: Path) -> None:
        handler = json_handler(tmp_path / "nonexistent" / "dir" / "audit.jsonl")
        event = AuditEvent(
            timestamp="2026-01-01T00:00:00Z",
            agent_spiffe_id="spiffe://test",
            sponsor="dev",
            allowed=True,
            execution_time_ms=0.5,
        )
        # Should not raise
        handler(event)


# ── Integration Tests: ACM.check() with AuditLogger ─────────────


class TestACMCheckWithAudit:
    """Integration tests: ACM.check() with AuditLogger."""

    def test_authorized_request_logged(self, valid_acm: ACM, audit_logger: AuditLogger) -> None:
        decision = valid_acm.check(
            resource="kb",
            action="read",
            logger=audit_logger,
        )
        assert decision.allowed is True
        assert len(audit_logger.events) == 1
        logged = audit_logger.events[0]
        assert logged.allowed is True
        assert logged.agent_spiffe_id == "spiffe://acme.org/agent/bot"
        assert logged.sponsor == "dev@acme.org"
        assert logged.resource == "kb"
        assert logged.action == "read"

    def test_unauthorized_request_logged(self, valid_acm: ACM, audit_logger: AuditLogger) -> None:
        decision = valid_acm.check(
            resource="admin",
            action="shutdown",
            logger=audit_logger,
        )
        assert decision.allowed is False
        assert len(audit_logger.events) == 1
        logged = audit_logger.events[0]
        assert logged.allowed is False
        assert logged.failed_constraint == "capability"

    def test_budget_exceeded_logged(self, constrained_acm: ACM, audit_logger: AuditLogger) -> None:
        decision = constrained_acm.check(
            resource="email",
            action="send",
            cost=0.10,  # exceeds 0.05
            logger=audit_logger,
        )
        assert decision.allowed is False
        assert len(audit_logger.events) == 1
        logged = audit_logger.events[0]
        assert logged.allowed is False
        assert logged.failed_constraint == "max_cost_per_session"
        assert "cost" in logged.remaining_budget

    def test_blocked_tool_logged(self, constrained_acm: ACM, audit_logger: AuditLogger) -> None:
        decision = constrained_acm.check(
            resource="email",
            action="send",
            tool="send_spam",
            logger=audit_logger,
        )
        assert decision.allowed is False
        assert len(audit_logger.events) == 1
        logged = audit_logger.events[0]
        assert logged.failed_constraint == "disallowed_tools"

    def test_timing_measured(self, valid_acm: ACM, audit_logger: AuditLogger) -> None:
        valid_acm.check(
            resource="kb",
            action="read",
            logger=audit_logger,
        )
        logged = audit_logger.events[0]
        assert logged.execution_time_ms > 0

    def test_logging_does_not_change_decision(self, valid_acm: ACM) -> None:
        """Logging must never alter the authorization decision."""
        logger = AuditLogger(store_events=True)
        decision_with = valid_acm.check(resource="kb", action="read", logger=logger)
        decision_without = valid_acm.check(resource="kb", action="read")
        assert decision_with.allowed == decision_without.allowed

    def test_logger_is_optional(self, valid_acm: ACM) -> None:
        """Calling check() without logger should still work as before."""
        decision = valid_acm.check(resource="kb", action="read")
        assert decision.allowed is True

    def test_multiple_checks_each_logged(self, valid_acm: ACM, audit_logger: AuditLogger) -> None:
        valid_acm.check(resource="kb", action="read", logger=audit_logger)
        valid_acm.check(resource="email", action="send", logger=audit_logger)
        assert len(audit_logger.events) == 2

    def test_expired_acm_logged(self, expired_acm: ACM, audit_logger: AuditLogger) -> None:
        time.sleep(1.1)
        decision = expired_acm.check(resource="kb", action="read", logger=audit_logger)
        assert decision.allowed is False
        assert len(audit_logger.events) == 1
        assert audit_logger.events[0].failed_constraint == "expired"

    def test_with_cost_and_tokens_logged(
        self, constrained_acm: ACM, audit_logger: AuditLogger
    ) -> None:
        decision = constrained_acm.check(
            resource="email",
            action="send",
            cost=0.01,
            session_cost=0.04,
            session_tokens=500,
            model="gpt-5",
            logger=audit_logger,
        )
        assert decision.allowed is True
        logged = audit_logger.events[0]
        assert logged.model == "gpt-5"
        assert logged.cost == 0.01
        assert logged.session_cost == 0.04
        assert logged.session_tokens == 500


class TestMeasureHelper:
    """Tests for the ``measure()`` helper."""

    def test_measure_returns_none_without_logger(self) -> None:
        recorder = _measure(None, agent_spiffe_id="spiffe://test", sponsor="dev")
        result = recorder(True, "ok", None, {})
        assert result is None

    def test_measure_returns_event_with_logger(self, audit_logger: AuditLogger) -> None:
        recorder = _measure(
            audit_logger,
            agent_spiffe_id="spiffe://test",
            sponsor="dev",
            resource="kb",
            action="read",
        )
        event = recorder(True, "ok", None, {"cost": 0.05})
        assert event is not None
        assert event.allowed is True
        assert event.resource == "kb"
        assert event.execution_time_ms > 0


class TestIntegrationWithConsole:
    """End-to-end: ACM.check() with console handler."""

    def test_console_output(self, valid_acm: ACM) -> None:
        logger = AuditLogger(handlers=[console_handler], store_events=True)
        with mock.patch("builtins.print") as mock_print:
            decision = valid_acm.check(resource="kb", action="read", logger=logger)
            assert decision.allowed is True
            mock_print.assert_called_once()


class TestIntegrationWithJSON:
    """End-to-end: ACM.check() with JSON file handler."""

    def test_json_file_output(self, valid_acm: ACM, tmp_path: Path) -> None:
        log_file = tmp_path / "audit.jsonl"
        logger = AuditLogger(
            handlers=[json_handler(log_file)],
            store_events=True,
        )
        decision = valid_acm.check(resource="kb", action="read", logger=logger)
        assert decision.allowed is True
        assert log_file.exists()
        data = json.loads(log_file.read_text().strip())
        assert data["allowed"] is True
        assert data["resource"] == "kb"
