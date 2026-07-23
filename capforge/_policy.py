"""Runtime authorization engine for CapForge.

Transforms CapForge from a static manifest library into a runtime
authorization engine. The engine answers the question:

    "May this action execute right now?"

Instead of:
    "Does this capability exist?"

The public interface is ``ACM.check()``. The internal evaluators
(``RuntimeEvaluator``, ``ConstraintEvaluator``, ``BudgetEvaluator``)
are implementation details.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from capforge._exceptions import ACMExpiredError
from capforge._model import Constraints, _ACMModel

# ── Public Types ──────────────────────────────────────────────────


@dataclass
class PolicyDecision:
    """The result of a runtime authorization check.

    Attributes
    ----------
    allowed:
        Whether the action is authorized.
    reason:
        Human-readable explanation of the decision.
    failed_constraint:
        Which specific constraint was violated, if any.
        Example: ``"max_cost_per_session"``, ``"capability"``, ``"expired"``.
    remaining_budget:
        If a budget constraint was evaluated, shows remaining capacity.
        Keys are constraint names (e.g., ``"cost"``, ``"tokens"``).
    """

    allowed: bool
    reason: str | None = None
    failed_constraint: str | None = None
    remaining_budget: dict[str, float] = field(default_factory=dict)


# ── Internal Evaluators ──────────────────────────────────────────


class BudgetEvaluator:
    """Evaluates cost and token budget constraints.

    Does NOT raise exceptions — returns a ``(allowed, remaining, reason)`` tuple.
    """

    @staticmethod
    def check_cost(
        constraints: Constraints | None,
        cost: float | None,
        session_cost: float | None,
    ) -> tuple[bool, dict[str, float], str | None]:
        """Check that the action's cost + session cost stays within budget.

        Returns (allowed, remaining_budget, failed_constraint_name).
        """
        remaining: dict[str, float] = {}

        if constraints is None or constraints.max_cost_per_session is None:
            return True, remaining, None

        budget = constraints.max_cost_per_session

        # Session cost check
        if session_cost is not None and session_cost > budget:
            remaining["cost"] = budget
            return False, remaining, "max_cost_per_session"

        # Single action cost check
        if cost is not None and cost > budget:
            remaining["cost"] = budget
            return False, remaining, "max_cost_per_session"

        # Both checks pass — compute remaining budget
        used = (session_cost or 0.0) + (cost or 0.0)
        remaining["cost"] = max(0.0, budget - used)
        return True, remaining, None

    @staticmethod
    def check_tokens(
        constraints: Constraints | None,
        session_tokens: int | None,
    ) -> tuple[bool, dict[str, float], str | None]:
        """Check that the session token count stays within budget."""
        remaining: dict[str, float] = {}

        if constraints is None or constraints.max_tokens_per_session is None:
            return True, remaining, None

        budget = float(constraints.max_tokens_per_session)

        if session_tokens is not None and session_tokens > constraints.max_tokens_per_session:
            remaining["tokens"] = budget
            return False, remaining, "max_tokens_per_session"

        remaining["tokens"] = max(0.0, budget - float(session_tokens or 0))
        return True, remaining, None


class ConstraintEvaluator:
    """Evaluates model, tool, and execution time constraints.

    Does NOT raise exceptions — returns a ``(allowed, reason)`` tuple.
    """

    @staticmethod
    def check_model(
        constraints: Constraints | None,
        model: str | None,
    ) -> tuple[bool, str | None]:
        """Check that *model* is in the allowed_models list (if set)."""
        if constraints is None or constraints.allowed_models is None:
            return True, None
        if model is None:
            return True, None
        if model in constraints.allowed_models:
            return True, None
        return False, "allowed_models"

    @staticmethod
    def check_tool(
        constraints: Constraints | None,
        tool_name: str | None,
    ) -> tuple[bool, str | None]:
        """Check that *tool_name* is not in the disallowed_tools list."""
        if constraints is None or constraints.disallowed_tools is None:
            return True, None
        if tool_name is None:
            return True, None
        if tool_name not in constraints.disallowed_tools:
            return True, None
        return False, "disallowed_tools"

    @staticmethod
    def check_execution_time(
        constraints: Constraints | None,
        execution_seconds: float | None,
    ) -> tuple[bool, str | None]:
        """Check that execution time is within the allowed limit."""
        if constraints is None or constraints.max_execution_seconds is None:
            return True, None
        if execution_seconds is None:
            return True, None
        if execution_seconds <= constraints.max_execution_seconds:
            return True, None
        return False, "max_execution_seconds"


class RuntimeEvaluator:
    """Main runtime evaluator — orchestrates all checks.

    This is the internal implementation behind ``ACM.check()``.
    """

    def __init__(self) -> None:
        self._budget = BudgetEvaluator()
        self._constraint = ConstraintEvaluator()

    def check(
        self,
        acm: _ACMModel,
        *,
        resource: str | None = None,
        action: str | None = None,
        tool: str | None = None,
        cost: float | None = None,
        session_cost: float | None = None,
        session_tokens: int | None = None,
        model: str | None = None,
        execution_seconds: float | None = None,
        logger: Any | None = None,
    ) -> PolicyDecision:
        """Evaluate an action against an ACM document at runtime.

        Parameters
        ----------
        acm:
            The ACM document to evaluate.
        resource:
            Resource type to check in capabilities.
        action:
            Action to check in capabilities.
        tool:
            Tool name to check against ``disallowed_tools``.
        cost:
            Cost of this single action in USD.
        session_cost:
            Total cost so far in the current session in USD.
        session_tokens:
            Total tokens so far in the current session.
        model:
            Model name to check against ``allowed_models``.
        execution_seconds:
            Execution time so far in seconds.
        logger:
            Optional audit logger. If provided, the decision is logged
            with full context. Logging never changes the decision.

        Returns
        -------
        PolicyDecision
            Structured result with decision, reason, and remaining budget.
        """
        remaining_budget: dict[str, float] = {}

        # ── Measure execution time if logging ──────────────────
        record = self._make_recorder(
            logger,
            acm,
            resource=resource,
            action=action,
            tool=tool,
            cost=cost,
            session_cost=session_cost,
            session_tokens=session_tokens,
            model=model,
            execution_seconds=execution_seconds,
        )

        # ── 1. Temporal check ─────────────────────────────────
        try:
            self._check_temporal(acm)
        except ACMExpiredError as e:
            decision = PolicyDecision(
                allowed=False,
                reason=str(e),
                failed_constraint="expired",
            )
            record(decision)
            return decision

        # ── 2. Capability check ───────────────────────────────
        if resource is not None or action is not None:
            cap_decision = self._check_capability(acm, resource, action)
            if not cap_decision.allowed:
                record(cap_decision)
                return cap_decision

        # ── 3. Model constraint ───────────────────────────────
        model_ok, model_fail = self._constraint.check_model(acm.constraints, model)
        if not model_ok:
            decision = PolicyDecision(
                allowed=False,
                reason=f"Model '{model}' is not in allowed_models",
                failed_constraint=model_fail,
            )
            record(decision)
            return decision

        # ── 4. Tool constraint ────────────────────────────────
        tool_ok, tool_fail = self._constraint.check_tool(acm.constraints, tool)
        if not tool_ok:
            decision = PolicyDecision(
                allowed=False,
                reason=f"Tool '{tool}' is disallowed",
                failed_constraint=tool_fail,
            )
            record(decision)
            return decision

        # ── 5. Execution time constraint ──────────────────────
        time_ok, time_fail = self._constraint.check_execution_time(
            acm.constraints, execution_seconds
        )
        if not time_ok:
            decision = PolicyDecision(
                allowed=False,
                reason=f"Execution time {execution_seconds}s exceeds max allowed",
                failed_constraint=time_fail,
            )
            record(decision)
            return decision

        # ── 6. Budget checks ──────────────────────────────────
        budget_ok, budget_remaining, cost_fail = self._budget.check_cost(
            acm.constraints, cost, session_cost
        )
        remaining_budget.update(budget_remaining)
        if not budget_ok:
            decision = PolicyDecision(
                allowed=False,
                reason=_budget_fail_reason(cost_fail, cost, session_cost),
                failed_constraint=cost_fail,
                remaining_budget=remaining_budget,
            )
            record(decision)
            return decision

        tokens_ok, tokens_remaining, tokens_fail = self._budget.check_tokens(
            acm.constraints, session_tokens
        )
        remaining_budget.update(tokens_remaining)
        if not tokens_ok:
            decision = PolicyDecision(
                allowed=False,
                reason=f"Session token budget exceeded ({session_tokens} tokens used)",
                failed_constraint=tokens_fail,
                remaining_budget=remaining_budget,
            )
            record(decision)
            return decision

        # ── All checks passed ─────────────────────────────────
        decision = PolicyDecision(
            allowed=True,
            reason="Action authorized",
            remaining_budget=remaining_budget,
        )
        record(decision)
        return decision

    def _make_recorder(
        self,
        logger: Any | None,
        acm: _ACMModel,
        **kwargs: Any,
    ) -> Any:
        """Create a recorder function for audit logging.

        If no logger is provided, returns a no-op callable.
        """
        if logger is None:
            return lambda _decision: None

        # Deferred import to keep capforge core dependency-free
        try:
            from capforge_audit.logger import measure as _measure  # noqa: PLC0415
        except ImportError:
            return lambda _decision: None

        recorder = _measure(
            logger,
            agent_spiffe_id=acm.agent.spiffe_id,
            sponsor=acm.human_sponsor,
            **kwargs,
        )

        def _record(decision: PolicyDecision) -> None:
            recorder(
                decision.allowed,
                decision.reason,
                decision.failed_constraint,
                decision.remaining_budget,
            )

        return _record

    def _check_temporal(self, acm: _ACMModel) -> None:
        """Check temporal validity — raises ACMExpiredError if invalid."""
        now = datetime.now(UTC)
        expires = (
            acm.expires_at.replace(tzinfo=UTC) if acm.expires_at.tzinfo is None else acm.expires_at
        )
        if now > expires:
            raise ACMExpiredError(f"ACM expired at {acm.expires_at}")

        if acm.not_before is not None:
            nb = (
                acm.not_before.replace(tzinfo=UTC)
                if acm.not_before.tzinfo is None
                else acm.not_before
            )
            if now < nb:
                raise ACMExpiredError(f"ACM is not yet valid until {acm.not_before}")

    def _check_capability(
        self,
        acm: _ACMModel,
        resource: str | None,
        action: str | None,
    ) -> PolicyDecision:
        """Check that the capability exists in the ACM."""
        if resource is None or action is None:
            return PolicyDecision(allowed=True)

        for cap in acm.capabilities:
            if cap.resource == resource and cap.action == action:
                return PolicyDecision(allowed=True)

        return PolicyDecision(
            allowed=False,
            reason=f"Capability '{resource}:{action}' is not authorized",
            failed_constraint="capability",
        )


def _budget_fail_reason(
    failed: str | None,
    cost: float | None,
    session_cost: float | None,
) -> str:
    """Build a human-readable budget failure message."""
    if failed == "max_cost_per_session":
        if session_cost is not None and (cost is None or session_cost > (cost or 0)):
            return f"Session cost {session_cost} exceeds budget"
        return f"Action cost {cost} exceeds budget"
    return "Budget constraint exceeded"
