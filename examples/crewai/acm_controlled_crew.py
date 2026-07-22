"""CapForge x CrewAI - ACM-controlled tool execution example.

Demonstrates wrapping CrewAI tools with CapForge ACM authorization checks.

Prerequisites:
    pip install capforge crewai

Usage:
    python examples/crewai/acm_controlled_crew.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM, Capability
from capforge._crypto import generate_private_key

# -- ACM-controlled CrewAI tool wrapper -----------------------------


class ACMControlledCrewTool:
    """Wraps a CrewAI-compatible tool with ACM authorization checks.

    Parameters
    ----------
    tool:
        Any callable with a ``_run(self, *args, **kwargs)`` method
        (standard CrewAI tool interface). Can also be a plain function.
    acm:
        The ACM document authorizing this tool.
    resource:
        The resource type this tool accesses.
    action:
        The action this tool performs.
    name:
        Display name for the tool.
    """

    def __init__(
        self,
        tool: Any,
        acm: ACM,
        resource: str,
        action: str,
        name: str = "",
    ) -> None:
        self._tool = tool
        self._acm = acm
        self._resource = resource
        self._action = action
        self.name = name or getattr(tool, "name", tool.__class__.__name__)

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """Execute the tool after checking ACM authorization.

        Parameters
        ----------
        *args:
            Positional arguments forwarded to the inner tool.
        **kwargs:
            Keyword arguments forwarded to the inner tool.

        Returns
        -------
        str
            The inner tool's output as a string.

        Raises
        ------
        PermissionError
            If the ACM is invalid or the capability is not authorized.
        """
        acm = self._acm
        result = acm.check(
            resource=self._resource,
            action=self._action,
            tool=self.name,
        )

        if not result.allowed:
            raise PermissionError(
                f"ACM denied: {result.reason} (constraint: {result.failed_constraint})"
            )

        # CrewAI tools typically have a _run() method
        if hasattr(self._tool, "_run"):
            return self._tool._run(*args, **kwargs)  # type: ignore[no-any-return]
        return str(self._tool(*args, **kwargs))

    def __call__(self, *args: Any, **kwargs: Any) -> str:
        """Allow the wrapper to be called like a regular function."""
        return self._run(*args, **kwargs)


# -- Tools ----------------------------------------------------------


class SearchKnowledgeBase:
    """CrewAI-compatible tool: search the company knowledge base."""

    name = "search_kb"

    def _run(self, query: str) -> str:
        return f"Knowledge base results for: {query}"


class SendEmail:
    """CrewAI-compatible tool: send an email."""

    name = "send_email"

    def _run(self, recipient: str, message: str) -> str:
        return f"Email sent to {recipient}: {message}"


class DeleteUser:
    """CrewAI-compatible tool: delete a user account."""

    name = "delete_user"

    def _run(self, user_id: str) -> str:
        return f"User {user_id} deleted."


# -- Example --------------------------------------------------------


def main() -> None:
    """Run the CrewAI CapForge integration example."""
    print("=" * 70)
    print("CapForge x CrewAI - ACM-Controlled Agent Example")
    print("=" * 70)

    # Create and sign an ACM
    key = generate_private_key()

    acm = ACM.create(
        spiffe_id="spiffe://acme-corp.com/agent/research-bot",
        sponsor="alice@acme-corp.com",
        capabilities=[
            Capability(resource="knowledge_base", action="read"),
            Capability(resource="email", action="send"),
        ],
        ttl=3600,
    )
    acm.sign(key)

    print(f"\nCreated ACM for agent: {acm.spiffe_id}")
    print(f"   Authorized capabilities: {len(acm.capabilities_list)}")
    for cap in acm.capabilities_list:
        print(f"     - {cap.resource}:{cap.action}")

    # Create wrapped tools
    search_tool = ACMControlledCrewTool(
        tool=SearchKnowledgeBase(),
        acm=acm,
        resource="knowledge_base",
        action="read",
        name="search_kb",
    )

    delete_tool = ACMControlledCrewTool(
        tool=DeleteUser(),
        acm=acm,
        resource="user_management",
        action="delete",
        name="delete_user",
    )

    # Authorized call
    print("\n" + "-" * 70)
    print("TEST: AUTHORIZED tool call")
    print("   Tool: search_kb (capability: knowledge_base:read)")
    print("-" * 70)

    try:
        result = search_tool(query="ACM protocol")
        print(f"   Tool executed successfully: {result}")
    except PermissionError as e:
        print(f"   Unexpected permission error: {e}")

    # Unauthorized call
    print("\n" + "-" * 70)
    print("TEST: UNAUTHORIZED tool call")
    print("   Tool: delete_user (capability: user_management:delete)")
    print("-" * 70)

    try:
        delete_tool(user_id="user123")
        print("   Tool should have been blocked!")
    except PermissionError as e:
        print(f"   Correctly blocked: {e}")

    # Expired ACM
    print("\n" + "-" * 70)
    print("TEST: EXPIRED ACM")
    print("-" * 70)

    expired_acm = ACM.create(
        spiffe_id="spiffe://acme-corp.com/agent/expired",
        sponsor="bob@acme-corp.com",
        capabilities=[Capability(resource="knowledge_base", action="read")],
        ttl=0,  # expires immediately
    )
    time.sleep(0.1)

    expired_tool = ACMControlledCrewTool(
        tool=SearchKnowledgeBase(),
        acm=expired_acm,
        resource="knowledge_base",
        action="read",
        name="search_kb",
    )

    try:
        expired_tool(query="test")
        print("   Tool should have been blocked!")
    except PermissionError as e:
        print(f"   Correctly blocked: {e}")

    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == "__main__":
    main()
