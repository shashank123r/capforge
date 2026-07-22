"""Custom exceptions for remote ACM distribution."""

from __future__ import annotations


class ACMRemoteError(Exception):
    """Base exception for all remote ACM errors."""


class ACMFetchError(ACMRemoteError):
    """Raised when an ACM cannot be fetched from a remote source."""


class ACMCacheError(ACMRemoteError):
    """Raised when cache operations fail."""


class ACMOfflineError(ACMRemoteError):
    """Raised when no network is available and no cached manifest exists."""


class ACMInvalidSignatureError(ACMRemoteError):
    """Raised when a fetched ACM has an invalid or missing signature."""


class ACMHTTPError(ACMRemoteError):
    """Raised when the HTTP response indicates an error.

    Attributes
    ----------
    status_code:
        The HTTP status code.
    """

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        self.status_code: int | None = status_code
        super().__init__(message)
