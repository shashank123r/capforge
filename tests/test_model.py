"""Tests for the Capability and Constraints Pydantic models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from capforge import Capability, Constraints


class TestCapability:
    """Capability model behaviour."""

    def test_minimal(self) -> None:
        cap = Capability(resource="kb", action="read")
        assert cap.resource == "kb"
        assert cap.action == "read"
        assert cap.constraints is None

    def test_with_constraints(self) -> None:
        cap = Capability(
            resource="tickets",
            action="write",
            constraints={"status": "resolved_only"},
        )
        assert cap.constraints == {"status": "resolved_only"}

    def test_requires_resource(self) -> None:
        with pytest.raises(ValidationError):
            Capability(action="read")  # type: ignore[call-arg]

    def test_requires_action(self) -> None:
        with pytest.raises(ValidationError):
            Capability(resource="kb")  # type: ignore[call-arg]


class TestConstraints:
    """Constraints model behaviour."""

    def test_empty(self) -> None:
        c = Constraints()
        assert c.max_cost_per_session is None
        assert c.allowed_models is None

    def test_negative_cost(self) -> None:
        with pytest.raises(ValidationError):
            Constraints(max_cost_per_session=-1.0)

    def test_all_fields(self) -> None:
        c = Constraints(
            max_cost_per_session=0.05,
            max_tokens_per_session=100_000,
            allowed_models=["gpt-5"],
            disallowed_tools=["delete_all"],
            max_execution_seconds=300,
        )
        assert c.max_cost_per_session == 0.05
        assert c.max_tokens_per_session == 100_000
        assert c.allowed_models == ["gpt-5"]
        assert c.disallowed_tools == ["delete_all"]
        assert c.max_execution_seconds == 300
