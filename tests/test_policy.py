"""Tests for the CapForge runtime policy engine.

Covers: allowed actions, denied actions, expired manifests, cost limits,
token budgets, blocked tools, invalid models, missing capabilities,
and edge cases.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from capforge import ACM, Capability, Constraints, PolicyDecision
from capforge._policy import BudgetEvaluator, ConstraintEvaluator

# ── Fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def basic_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://org/bot",
        sponsor="dev@org.com",
        capabilities=[Capability(resource="kb", action="read")],
        ttl=3600,
    )


@pytest.fixture
def constrained_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://org/bot",
        sponsor="dev@org.com",
        capabilities=[
            Capability(resource="kb", action="read"),
            Capability(resource="email", action="send"),
        ],
        constraints=Constraints(
            max_cost_per_session=0.50,
            max_tokens_per_session=100_000,
            allowed_models=["gpt-5", "claude-4"],
            disallowed_tools=["delete_user", "send_spam"],
            max_execution_seconds=300,
        ),
        ttl=3600,
    )


@pytest.fixture
def expired_acm() -> ACM:
    data: dict[str, object] = {
        "acm_version": "1.0",
        "agent": {"spiffe_id": "spiffe://org/bot"},
        "human_sponsor": "dev@org.com",
        "capabilities": [{"resource": "kb", "action": "read"}],
        "issuer": "spiffe://org/bot",
        "expires_at": "2020-01-01T00:00:00Z",
    }
    return ACM.load(data)


# ── ACM.check() Integration Tests ─────────────────────────────────


class TestACMMethod:
    """ACM.check() public API."""

    def test_allowed_action(self, basic_acm: ACM) -> None:
        result = basic_acm.check(resource="kb", action="read")
        assert result.allowed
        assert result.reason == "Action authorized"

    def test_missing_capability(self, basic_acm: ACM) -> None:
        result = basic_acm.check(resource="db", action="delete")
        assert not result.allowed
        assert result.failed_constraint == "capability"

    def test_expired(self, expired_acm: ACM) -> None:
        result = expired_acm.check(resource="kb", action="read")
        assert not result.allowed
        assert result.failed_constraint == "expired"

    def test_check_with_resource_only(self, basic_acm: ACM) -> None:
        """When action is None, capability check is skipped."""
        result = basic_acm.check(resource="kb")
        assert result.allowed

    def test_check_with_no_args(self, basic_acm: ACM) -> None:
        """No args means only temporal check runs."""
        result = basic_acm.check()
        assert result.allowed

    def test_not_before_future(self) -> None:
        future = datetime.now(UTC) + timedelta(days=30)
        acm = ACM.create(
            spiffe_id="spiffe://org/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
            not_before=future,
            ttl=3600 * 24 * 60,
        )
        result = acm.check(resource="kb", action="read")
        assert not result.allowed
        assert result.failed_constraint == "expired"

    def test_returns_policy_decision_type(self, basic_acm: ACM) -> None:
        result = basic_acm.check(resource="kb", action="read")
        assert isinstance(result, PolicyDecision)


class TestWithConstraints:
    """ACM.check() with all constraint types."""

    def test_exceed_cost(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            cost=0.60,
        )
        assert not result.allowed
        assert result.failed_constraint == "max_cost_per_session"
        assert "cost" in result.remaining_budget

    def test_exceed_session_cost(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            session_cost=0.60,
        )
        assert not result.allowed
        assert result.failed_constraint == "max_cost_per_session"

    def test_under_cost(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            cost=0.10,
            session_cost=0.10,
        )
        assert result.allowed
        assert result.remaining_budget.get("cost", 0) > 0

    def test_exceed_tokens(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            session_tokens=200_000,
        )
        assert not result.allowed
        assert result.failed_constraint == "max_tokens_per_session"

    def test_under_tokens(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            session_tokens=10_000,
        )
        assert result.allowed
        assert result.remaining_budget.get("tokens", 0) > 0

    def test_blocked_tool(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            tool="delete_user",
        )
        assert not result.allowed
        assert result.failed_constraint == "disallowed_tools"

    def test_allowed_tool(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            tool="search_kb",
        )
        assert result.allowed

    def test_invalid_model(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            model="llama-3",
        )
        assert not result.allowed
        assert result.failed_constraint == "allowed_models"

    def test_allowed_model(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            model="gpt-5",
        )
        assert result.allowed

    def test_exceed_execution_time(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            execution_seconds=500,
        )
        assert not result.allowed
        assert result.failed_constraint == "max_execution_seconds"

    def test_within_execution_time(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            execution_seconds=30,
        )
        assert result.allowed


class TestCombined:
    """Multiple constraints evaluated together."""

    def test_all_checks_pass(self, constrained_acm: ACM) -> None:
        result = constrained_acm.check(
            resource="kb",
            action="read",
            tool="search_kb",
            cost=0.05,
            session_cost=0.10,
            session_tokens=5_000,
            model="gpt-5",
            execution_seconds=30,
        )
        assert result.allowed
        assert result.remaining_budget["cost"] > 0
        assert result.remaining_budget["tokens"] > 0

    def test_multiple_failures_first_wins(self, constrained_acm: ACM) -> None:
        """Capability failure should be reported before budget."""
        result = constrained_acm.check(
            resource="db",
            action="delete",
            cost=999.0,
        )
        assert not result.allowed
        assert result.failed_constraint == "capability"


# ── BudgetEvaluator Unit Tests ────────────────────────────────────


class TestBudgetEvaluator:
    """Unit tests for BudgetEvaluator."""

    def test_no_constraints(self) -> None:
        allowed, _remaining, _fail = BudgetEvaluator.check_cost(None, 1.0, None)
        assert allowed

    def test_cost_within_budget(self) -> None:
        cons = Constraints(max_cost_per_session=1.0)
        allowed, remaining, _fail = BudgetEvaluator.check_cost(cons, 0.50, None)
        assert allowed
        assert remaining["cost"] == 0.50

    def test_cost_exceeds_budget(self) -> None:
        cons = Constraints(max_cost_per_session=1.0)
        allowed, _remaining, fail = BudgetEvaluator.check_cost(cons, 1.50, None)
        assert not allowed
        assert fail == "max_cost_per_session"

    def test_tokens_within_budget(self) -> None:
        cons = Constraints(max_tokens_per_session=1000)
        allowed, remaining, _fail = BudgetEvaluator.check_tokens(cons, 500)
        assert allowed
        assert remaining["tokens"] == 500.0

    def test_tokens_exceed_budget(self) -> None:
        cons = Constraints(max_tokens_per_session=1000)
        allowed, _remaining, fail = BudgetEvaluator.check_tokens(cons, 2000)
        assert not allowed
        assert fail == "max_tokens_per_session"


# ── ConstraintEvaluator Unit Tests ────────────────────────────────


class TestConstraintEvaluator:
    """Unit tests for ConstraintEvaluator."""

    def test_model_allowed(self) -> None:
        cons = Constraints(allowed_models=["gpt-5"])
        allowed, _fail = ConstraintEvaluator.check_model(cons, "gpt-5")
        assert allowed

    def test_model_denied(self) -> None:
        cons = Constraints(allowed_models=["gpt-5"])
        allowed, fail = ConstraintEvaluator.check_model(cons, "llama-3")
        assert not allowed
        assert fail == "allowed_models"

    def test_no_model_constraint(self) -> None:
        allowed, _fail = ConstraintEvaluator.check_model(None, "llama-3")
        assert allowed

    def test_tool_allowed(self) -> None:
        cons = Constraints(disallowed_tools=["delete_user"])
        allowed, _fail = ConstraintEvaluator.check_tool(cons, "search_kb")
        assert allowed

    def test_tool_denied(self) -> None:
        cons = Constraints(disallowed_tools=["delete_user"])
        allowed, fail = ConstraintEvaluator.check_tool(cons, "delete_user")
        assert not allowed
        assert fail == "disallowed_tools"

    def test_execution_time_within(self) -> None:
        cons = Constraints(max_execution_seconds=300)
        allowed, _fail = ConstraintEvaluator.check_execution_time(cons, 30)
        assert allowed

    def test_execution_time_exceeded(self) -> None:
        cons = Constraints(max_execution_seconds=300)
        allowed, fail = ConstraintEvaluator.check_execution_time(cons, 500)
        assert not allowed
        assert fail == "max_execution_seconds"

    def test_missing_constraint_returns_true(self) -> None:
        allowed, _fail = ConstraintEvaluator.check_model(None, None)
        assert allowed

    def test_none_value_skips_check(self) -> None:
        cons = Constraints(allowed_models=["gpt-5"])
        allowed, _fail = ConstraintEvaluator.check_model(cons, None)
        assert allowed
