"""ACM-controlled LangGraph tool wrapper.

Provides ``ACMControlledTool`` — a tool wrapper that checks an ACM
document's capabilities before allowing tool execution.

Usage
-----
    from capforge import ACM, Capability
    from capforge_langgraph import ACMControlledTool
    from langchain_core.tools import tool

    # Load ACM manifest
    acm = ACM.load("manifest.json")

    # Decorate an existing tool
    @tool
    def search_kb(query: str) -> str:
        \"\"\"Search the knowledge base.\"\"\"
        return f"Results for: {query}"

    wrapped = ACMControlledTool(
        tool=search_kb,
        acm=acm,
        resource="knowledge_base",
        action="read",
    )
    # Calling wrapped.invoke({"query": "..."}) will:
    # 1. Check ACM validity
    # 2. Check capability exists in ACM
    # 3. Delegate to inner tool.invoke()
"""

from __future__ import annotations

from typing import Any

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool

from capforge import ACM


class ACMControlledTool(BaseTool):
    """Wraps a LangChain tool, checking ACM authorization before execution.

    Every invocation first verifies that the ACM document is valid (not
    expired, structurally sound) and that the requested capability
    (``resource:action``) is present in the ACM's capabilities list.

    If the check fails, a ``PermissionError`` is raised with a descriptive
    message.

    Parameters
    ----------
    tool:
        The LangChain ``BaseTool`` (or ``@tool`` decorated callable) to wrap.
    acm:
        The ACM document authorizing this tool.
    resource:
        The resource type this tool accesses (e.g., ``"knowledge_base"``).
    action:
        The action this tool performs (e.g., ``"read"``, ``"write"``).
    """

    tool: BaseTool
    """The underlying tool being wrapped."""

    acm_data: ACM
    """The ACM manifest authorizing tool execution."""

    resource: str
    """Resource type checked before tool execution."""

    action: str
    """Action checked before tool execution."""

    def __init__(
        self,
        tool: BaseTool,
        acm: ACM,
        resource: str,
        action: str,
    ) -> None:
        super().__init__(
            tool=tool,
            acm_data=acm,
            resource=resource,
            action=action,
            name=tool.name,
            description=tool.description,
            args_schema=tool.args_schema,
        )

    def invoke(
        self,
        input: Any,
        config: RunnableConfig | None = None,
        **kwargs: Any,
    ) -> Any:
        """Check authorization, then delegate to the wrapped tool.

        Parameters
        ----------
        input:
            Tool input.
        config:
            Optional runtime configuration.
        **kwargs:
            Additional keyword arguments.

        Returns
        -------
        Any
            The tool's output.

        Raises
        ------
        PermissionError
            If the ACM is invalid or the capability is not authorized.
        """
        self._check_authorization()
        return self.tool.invoke(input, config, **kwargs)

    def _run(self, *args: Any, **kwargs: Any) -> Any:
        """Execute the tool after verifying ACM authorization.

        This is called by LangChain's internal dispatch when ``invoke()``
        is used without overriding it directly. We delegate to ``invoke()``
        to avoid duplicating the authorization logic.
        """
        self._check_authorization()
        return self.tool._run(*args, **kwargs)

    async def _arun(self, *args: Any, **kwargs: Any) -> Any:
        """Async execution with ACM authorization check."""
        self._check_authorization()
        return await self.tool._arun(*args, **kwargs)

    async def ainvoke(
        self,
        input: Any,
        config: RunnableConfig | None = None,
        **kwargs: Any,
    ) -> Any:
        """Async check authorization, then delegate to the wrapped tool."""
        self._check_authorization()
        return await self.tool.ainvoke(input, config, **kwargs)

    def _check_authorization(self) -> None:
        """Check that the ACM allows this tool's capability.

        Uses the runtime policy engine (``ACM.check()``) for structured
        authorization decisions.

        Raises
        ------
        PermissionError
            If the ACM is invalid or the capability is not authorized.
        """
        acm = self.acm_data

        result = acm.check(
            resource=self.resource,
            action=self.action,
            tool=self.tool.name,
        )

        if not result.allowed:
            raise PermissionError(
                f"ACM denied: {result.reason} "
                f"(constraint: {result.failed_constraint})"
            )


def wrap_tools(
    tools: list[BaseTool],
    acm: ACM,
    capabilities: list[tuple[str, str]],
) -> list[ACMControlledTool]:
    """Wrap multiple tools with ACM authorization.

    Parameters
    ----------
    tools:
        List of LangChain tools to wrap.
    acm:
        The ACM document authorizing these tools.
    capabilities:
        List of ``(resource, action)`` tuples, one per tool, in the
        same order as *tools*.

    Returns
    -------
    list[ACMControlledTool]
        The wrapped tools, ready to use in a LangGraph ``StateGraph``.

    Raises
    ------
    ValueError
        If the number of tools does not match the number of capabilities.
    """
    if len(tools) != len(capabilities):
        msg = (
            f"Number of tools ({len(tools)}) must match "
            f"number of capabilities ({len(capabilities)})."
        )
        raise ValueError(msg)

    wrapped: list[ACMControlledTool] = []
    for tool_item, (resource, action) in zip(tools, capabilities, strict=True):
        wrapped.append(
            ACMControlledTool(
                tool=tool_item,
                acm=acm,
                resource=resource,
                action=action,
            )
        )
    return wrapped
