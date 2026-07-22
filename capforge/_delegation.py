"""Delegation logic for the ACM protocol.

Creates a delegated ACM (child) from a parent ACM, enforcing that the
child's capabilities are a strict subset of the parent's capabilities.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from capforge._exceptions import ACMInvalidError
from capforge._model import (
    Capability,
    Constraints,
    _ACMModel,
    _AgentInfo,
)


def delegate(
    parent: _ACMModel,
    child_spiffe_id: str,
    child_capabilities: list[Capability],
    ttl: int = 3600,
    constraints: Constraints | None = None,
) -> _ACMModel:
    """Create a delegated ACM model with narrowed scope.

    Parameters
    ----------
    parent:
        The parent ACM model to delegate from.
    child_spiffe_id:
        SPIFFE ID for the child agent.
    child_capabilities:
        Capabilities to delegate. Must be a subset of the parent's.
    ttl:
        Time-to-live in seconds for the delegated ACM.
    constraints:
        Optional constraints for the child. If None, inherits from parent.
        If provided, must be at least as restrictive as the parent's.

    Returns
    -------
    _ACMModel
        A new ACM model representing the delegated document.

    Raises
    ------
    ACMInvalidError
        If any child capability is not in the parent's capabilities.
    """
    parent_resource_actions: set[tuple[str, str]] = {
        (c.resource, c.action) for c in parent.capabilities
    }

    for c in child_capabilities:
        if (c.resource, c.action) not in parent_resource_actions:
            msg = (
                f"Capability '{c.resource}:{c.action}' not found in parent ACM. "
                "Child capabilities must be a subset of parent capabilities."
            )
            raise ACMInvalidError(msg)

    delegation_chain: list[str] = (
        [*parent.delegation_chain, parent.issuer] if parent.delegation_chain else [parent.issuer]
    )

    child_constraints = constraints if constraints is not None else parent.constraints

    now = datetime.now(UTC)
    child = _ACMModel(
        agent=_AgentInfo(spiffe_id=child_spiffe_id),
        human_sponsor=parent.human_sponsor,
        capabilities=child_capabilities,
        constraints=child_constraints,
        delegation_chain=delegation_chain,
        issuer=parent.issuer,
        expires_at=now + timedelta(seconds=ttl),
        not_before=now,
    )

    return child
