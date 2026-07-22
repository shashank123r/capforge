"""Validation logic for ACM documents.

The ``_validate`` function validates an ACM document against rules that
cannot be expressed by the Pydantic model alone:

- Temporal bounds (not expired, not before ``not_before``).
- Delegation chain invariants (all entries are valid SPIFFE IDs).

Structural validation (SPIFFE ID patterns, version const, minimum capabilities)
is handled by the Pydantic model.
"""

from __future__ import annotations

from datetime import UTC, datetime

from capforge._exceptions import ACMExpiredError, ACMValidationError
from capforge._model import _ACMModel


def validate(acm: _ACMModel, reference_time: datetime | None = None) -> None:
    """Validate an ACM document, raising on any violation.

    Checks performed (Pydantic-level checks excluded — those fire during
    model construction):

    1. Temporal validity — ``expires_at`` and ``not_before``.
    2. Delegation chain — every entry is a valid SPIFFE ID.

    Parameters
    ----------
    acm:
        The ACM document to validate.
    reference_time:
        Reference time for temporal checks. Defaults to current UTC time.

    Raises
    ------
    ACMValidationError
        If the document fails any validation rule.
    ACMExpiredError
        If the document is expired or not yet valid.
    """
    errors: list[str] = []
    has_temporal_error = False

    if acm.delegation_chain:
        for i, entry in enumerate(acm.delegation_chain):
            if not entry.startswith("spiffe://"):
                errors.append(f"Invalid SPIFFE ID in delegation_chain[{i}]: {entry!r}")

    ref = reference_time or datetime.now(UTC)
    ref_utc = ref.replace(tzinfo=UTC) if ref.tzinfo is None else ref

    expires = (
        acm.expires_at.replace(tzinfo=UTC) if acm.expires_at.tzinfo is None else acm.expires_at
    )
    if ref_utc > expires:
        errors.append(f"ACM expired at {acm.expires_at} (reference: {ref})")
        has_temporal_error = True

    if acm.not_before is not None:
        nb = acm.not_before.replace(tzinfo=UTC) if acm.not_before.tzinfo is None else acm.not_before
        if ref_utc < nb:
            errors.append(f"ACM is not yet valid — not_before={acm.not_before} (reference: {ref})")
            has_temporal_error = True

    if errors:
        if has_temporal_error:
            raise ACMExpiredError("; ".join(errors))
        raise ACMValidationError("; ".join(errors))
