"""Authentication for the Policy Server.

Supports Bearer Token and optional API Key authentication.
"""

from __future__ import annotations

from fastapi import Depends, Request  # type: ignore[attr-defined]
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from capforge_server.exceptions import ForbiddenException, UnauthorizedException

_bearer_scheme = HTTPBearer(auto_error=False)


class AuthDependency:
    """FastAPI dependency for authentication.

    Parameters
    ----------
    bearer_token:
        The expected bearer token. If empty, bearer auth is skipped.
    api_key:
        The expected API key. If empty, API key auth is skipped.
        Looks for the key in the ``X-API-Key`` header.
    """

    def __init__(
        self,
        bearer_token: str = "",
        api_key: str = "",
    ) -> None:
        self._bearer_token = bearer_token
        self._api_key = api_key

    async def __call__(
        self,
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    ) -> str:
        """Authenticate the request.

        Returns the authenticated identity string.
        """
        # No auth configured — allow all
        if not self._bearer_token and not self._api_key:
            return "anonymous"

        # Try bearer token
        if credentials and credentials.scheme.lower() == "bearer":
            if not self._bearer_token:
                raise UnauthorizedException("Bearer authentication is not enabled")
            if credentials.credentials == self._bearer_token:
                return "admin"
            raise UnauthorizedException("Invalid bearer token")

        # Try API key
        api_key_value = request.headers.get(self._api_key_header(), "")
        if api_key_value and self._api_key:
            if api_key_value == self._api_key:
                return f"apikey:{api_key_value[:8]}..."
            raise ForbiddenException()

        # No credentials provided
        if self._bearer_token or self._api_key:
            raise UnauthorizedException("Authentication required")

        return "anonymous"

    @staticmethod
    def _api_key_header() -> str:
        """Get the API key header name."""
        return "X-API-Key"
