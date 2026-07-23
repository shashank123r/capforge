"""HTTP exception classes for the Policy Server."""

from __future__ import annotations

from fastapi import HTTPException, status  # type: ignore[attr-defined]


class NotFoundException(HTTPException):  # type: ignore[misc]
    """Raised when a requested ACM manifest is not found."""

    def __init__(self, agent_spiffe_id: str) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ACM manifest not found for agent: {agent_spiffe_id}",
        )


class ConflictException(HTTPException):  # type: ignore[misc]
    """Raised when an ACM manifest already exists for the given agent."""

    def __init__(self, agent_spiffe_id: str) -> None:
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"ACM manifest already exists for agent: {agent_spiffe_id}",
        )


class UnauthorizedException(HTTPException):  # type: ignore[misc]
    """Raised when authentication fails."""

    def __init__(self, detail: str = "Not authenticated") -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenException(HTTPException):  # type: ignore[misc]
    """Raised when an API key is invalid."""

    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid API key",
        )


class ACMValidationException(HTTPException):  # type: ignore[misc]
    """Raised when the provided ACM manifest fails validation."""

    def __init__(self, detail: str) -> None:
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"ACM validation failed: {detail}",
        )
