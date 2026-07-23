"""ACM-protected tool wrapping for MCP servers.

Provides two integration options:

1. ``acm_protected`` — a decorator that wraps any MCP tool function
   with ACM authorization. Works with any ``FastMCP`` instance.

2. ``ACMProtectedMCP`` — a ``FastMCP`` wrapper that provides
   ACM-protected tool registration out of the box.
"""

from __future__ import annotations

import functools
from typing import Any, Callable

from mcp.server.fastmcp import FastMCP

from capforge import ACM

from capforge_mcp._exceptions import MCPPermissionError


def acm_protected(
    acm: ACM,
    resource: str,
    action: str,
    *,
    tool_name: str | None = None,
    cost: float | None = None,
    session_cost: float | None = None,
    session_tokens: int | None = None,
    model: str | None = None,
    execution_seconds: float | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorate an MCP tool function with ACM authorization.

    The decorated function's metadata (name, docstring, type annotations)
    are preserved via ``functools.wraps``, so ``@mcp.tool()`` can still
    introspect the schema correctly.

    Parameters
    ----------
    acm:
        The ACM manifest authorizing tool execution.
    resource:
        Resource type this tool accesses (e.g., ``\"email\"``).
    action:
        Action this tool performs (e.g., ``\"send\"``).
    tool_name:
        Explicit tool name for the ACM check. Defaults to the function name.
    cost:
        Cost of this single action in USD.
    session_cost:
        Total session cost so far in USD.
    session_tokens:
        Total session tokens so far.
    model:
        Model name to check against allowed_models.
    execution_seconds:
        Execution time so far in seconds.

    Returns
    -------
    Callable
        A decorator that wraps the tool function with ACM authorization.

    Raises
    ------
    MCPPermissionError
        If the ACM denies the tool invocation (raised at call time).

    Example
    -------
        >>> from capforge import ACM
        >>> from capforge_mcp import acm_protected
        >>> from mcp.server.fastmcp import FastMCP
        >>>
        >>> mcp = FastMCP(\"MyServer\")
        >>> acm = ACM.load(\"manifest.json\")
        >>>
        >>> @mcp.tool()
        ... @acm_protected(acm=acm, resource=\"email\", action=\"send\")
        ... def send_email(to: str, body: str) -> str:
        ...     return f\"Sent to {to}: {body}\"
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        _effective_tool_name = tool_name or func.__name__

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = acm.check(
                resource=resource,
                action=action,
                tool=_effective_tool_name,
                cost=cost,
                session_cost=session_cost,
                session_tokens=session_tokens,
                model=model,
                execution_seconds=execution_seconds,
            )
            if not result.allowed:
                raise MCPPermissionError(
                    result=result,
                    tool_name=_effective_tool_name,
                )
            return func(*args, **kwargs)

        return wrapper

    return decorator


class ACMProtectedMCP:
    """A ``FastMCP`` wrapper that provides ACM-protected tool registration.

    This is the recommended way to add ACM authorization to an MCP server.
    It wraps a ``FastMCP`` instance and provides a ``tool()`` decorator
    that automatically checks ACM authorization before tool execution.

    Parameters
    ----------
    name:
        The server name (passed to ``FastMCP``).
    acm:
        The ACM manifest authorizing tool execution.

    Other ``FastMCP`` methods (``resource``, ``prompt``, ``run``) are
    delegated directly to the underlying ``FastMCP`` instance.

    Example
    -------
        >>> from capforge import ACM
        >>> from capforge_mcp import ACMProtectedMCP
        >>>
        >>> acm = ACM.load(\"manifest.json\")
        >>> mcp = ACMProtectedMCP(\"MyServer\", acm=acm)
        >>>
        >>> @mcp.tool(resource=\"email\", action=\"send\")
        ... def send_email(to: str, body: str) -> str:
        ...     return f\"Sent to {to}: {body}\"
        >>>
        >>> mcp.run(transport=\"stdio\")
    """

    def __init__(self, name: str, acm: ACM) -> None:
        self._acm = acm
        self._mcp = FastMCP(name)

    def tool(
        self,
        resource: str,
        action: str,
        *,
        name: str | None = None,
        cost: float | None = None,
        session_cost: float | None = None,
        session_tokens: int | None = None,
        model: str | None = None,
        execution_seconds: float | None = None,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Register an ACM-protected tool.

        Parameters
        ----------
        resource:
            Resource type this tool accesses (e.g., ``\"email\"``).
        action:
            Action this tool performs (e.g., ``\"send\"``).
        name:
            Optional explicit tool name. Defaults to the decorated function name.
        cost:
            Cost of this single action in USD.
        session_cost:
            Total session cost so far in USD.
        session_tokens:
            Total session tokens so far.
        model:
            Model name to check against allowed_models.
        execution_seconds:
            Execution time so far in seconds.

        Returns
        -------
        Callable
            Decorator that registers the tool with ACM protection.
        """

        def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
            protected = acm_protected(
                acm=self._acm,
                resource=resource,
                action=action,
                tool_name=name,
                cost=cost,
                session_cost=session_cost,
                session_tokens=session_tokens,
                model=model,
                execution_seconds=execution_seconds,
            )(func)
            return self._mcp.tool(name=name)(protected)

        return decorator

    def resource(self, *args: Any, **kwargs: Any) -> Any:
        """Register an MCP resource (delegated to FastMCP)."""
        return self._mcp.resource(*args, **kwargs)

    def prompt(self, *args: Any, **kwargs: Any) -> Any:
        """Register an MCP prompt (delegated to FastMCP)."""
        return self._mcp.prompt(*args, **kwargs)

    def run(self, *args: Any, **kwargs: Any) -> None:
        """Run the MCP server (delegated to FastMCP)."""
        self._mcp.run(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        """Fallback: delegate unknown attribute access to the FastMCP instance."""
        return getattr(self._mcp, name)
