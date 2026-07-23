"""Tests for ACM validation logic.

The validator checks temporal bounds and delegation chain invariants.
Structural validation (SPIFFE patterns, version const, capabilities min_length)
is handled by Pydantic at model-construction time.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from capforge._exceptions import ACMExpiredError, ACMValidationError
from capforge._model import _ACMModel
from capforge._validator import validate


def _make_model(overrides: dict[str, object]) -> _ACMModel:
    """Create an ACM model with defaults that can be overridden."""
    data: dict[str, object] = {
        "acm_version": "1.0",
        "agent": {"spiffe_id": "spiffe://acme.org/agent/bot"},
        "human_sponsor": "alice@acme.org",
        "capabilities": [{"resource": "kb", "action": "read"}],
        "issuer": "spiffe://acme.org/alice",
        "expires_at": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        "delegation_chain": ["spiffe://acme.org/root"],
        "not_before": datetime.now(UTC).isoformat(),
    }
    data.update(overrides)
    return _ACMModel.model_validate(data)


class TestValidator:
    """Validation logic."""

    def test_valid_document(self) -> None:
        model = _make_model({})
        validate(model)

    def test_expired_document(self) -> None:
        model = _make_model(
            {
                "expires_at": (datetime.now(UTC) - timedelta(hours=1)).isoformat(),
            }
        )
        with pytest.raises(ACMExpiredError):
            validate(model)

    def test_not_before_future(self) -> None:
        future = (datetime.now(UTC) + timedelta(days=3650)).isoformat()
        model = _make_model(
            {
                "not_before": future,
                "expires_at": (datetime.now(UTC) + timedelta(days=3660)).isoformat(),
            }
        )
        with pytest.raises(ACMExpiredError):
            validate(model)

    def test_bad_delegation_chain_entry(self) -> None:
        model = _make_model(
            {
                "delegation_chain": ["not-a-spiffe-id"],
            }
        )
        with pytest.raises(ACMValidationError):
            validate(model)

    def test_valid_minimal(self) -> None:
        model = _ACMModel.model_validate(
            {
                "acm_version": "1.0",
                "agent": {"spiffe_id": "spiffe://x/x"},
                "human_sponsor": "x",
                "capabilities": [{"resource": "x", "action": "y"}],
                "issuer": "spiffe://x/x",
                "expires_at": "2030-01-01T00:00:00Z",
            }
        )
        validate(model)
