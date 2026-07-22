"""Custom exception hierarchy for the ACM protocol."""


class ACMError(Exception):
    """Base exception for all ACM-related errors."""


class ACMValidationError(ACMError):
    """Raised when an ACM document fails validation."""


class ACMSignatureError(ACMError):
    """Raised when an ACM document's signature cannot be verified."""


class ACMExpiredError(ACMError):
    """Raised when an ACM document has expired or is not yet valid."""


class ACMInvalidError(ACMError):
    """Raised when an ACM document is structurally invalid."""
