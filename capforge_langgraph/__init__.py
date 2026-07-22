"""CapForge LangGraph Adapter.

Provides ACM-controlled tool wrapping for LangGraph agents.

Basic usage::

    from capforge import ACM, Capability
    from capforge_langgraph import ACMControlledTool, wrap_tools
    from langchain_core.tools import tool

    # Load manifest
    acm = ACM.load("manifest.json")

    # Define a tool
    @tool
    def search_kb(query: str) -> str:
        \"\"\"Search the knowledge base.\"\"\"
        return f"Results for: {query}"

    # Wrap with ACM check
    safe_tool = ACMControlledTool(
        tool=search_kb,
        acm=acm,
        resource="knowledge_base",
        action="read",
    )
"""

from __future__ import annotations

from capforge_langgraph._tool_wrapper import ACMControlledTool, wrap_tools

__all__: list[str] = [
    "ACMControlledTool",
    "wrap_tools",
]
