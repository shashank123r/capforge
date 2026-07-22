"""CapForge x OpenAI Agents SDK - ACM-controlled agent example.

Demonstrates wrapping OpenAI Agents SDK function tools with
CapForge ACM authorization checks.

Prerequisites:
    pip install capforge openai-agents

Usage:
    python examples/openai_agents/acm_controlled_agent.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM, Capability
from capforge._crypto import generate_private_key

# -- ACM-controlled function tool wrapper ---------------------------


class ACMControlledFunctionTool:
    """Wraps an OpenAI Agents SDK function tool with ACM authorization.

    Parameters
    ----------
    fn:
        The original function to wrap.
    acm:
        The ACM document authorizing this tool.
    resource:
        The resource type this tool accesses.
    action:
        The action this tool performs.
    name:
        Display name for the tool (defaults to function name).
    """

    def __init__(
        self,
        fn: Any,
        acm: ACM,
        resource: str,
        action: str,
        name: str = "",
    ) -> None:
        self._fn = fn
        self._acm = acm
        self._resource = resource
        self._action = action
        self.name = name or getattr(fn, "__name__", "unknown")

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        """Call the inner function after checking ACM authorization.

        Parameters
        ----------
        *args:
            Positional arguments forwarded to the inner function.
        **kwargs:
            Keyword arguments forwarded to the inner function.

        Returns
        -------
        Any
            The inner function's output.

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

        return self._fn(*args, **kwargs)


# -- Tools ----------------------------------------------------------


def search_knowledge_base(query: str) -> str:
    """Search the company knowledge base for information.

    Parameters
    ----------
    query:
        The search query string.

    Returns
    -------
    str
        Knowledge base results.
    """
    return f"Knowledge base results for: {query}"


def send_email(recipient: str, message: str) -> str:
    """Send an email to a recipient.

    Parameters
    ----------
    recipient:
        Email address of the recipient.
    message:
        Message content.

    Returns
    -------
    str
        Confirmation of sent email.
    """
    return f"Email sent to {recipient}: {message}"


def delete_user(user_id: str) -> str:
    """Delete a user account from the system.

    Parameters
    ----------
    user_id:
        The ID of the user to delete.

    Returns
    -------
    str
        Confirmation of deletion.
    """
    return f"User {user_id} deleted."


# -- Example --------------------------------------------------------


def main() -> None:
    """Run the OpenAI Agents SDK CapForge integration example."""
    print("=" * 70)
    print("CapForge x OpenAI Agents SDK - ACM-Controlled Agent Example")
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
    wrapped_search = ACMControlledFunctionTool(
        fn=search_knowledge_base,
        acm=acm,
        resource="knowledge_base",
        action="read",
        name="search_kb",
    )

    wrapped_delete = ACMControlledFunctionTool(
        fn=delete_user,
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
        result = wrapped_search(query="ACM protocol")
        print(f"   Tool executed successfully: {result}")
    except PermissionError as e:
        print(f"   Unexpected permission error: {e}")

    # Unauthorized call
    print("\n" + "-" * 70)
    print("TEST: UNAUTHORIZED tool call")
    print("   Tool: delete_user (capability: user_management:delete)")
    print("-" * 70)

    try:
        wrapped_delete(user_id="user123")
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

    expired_tool = ACMControlledFunctionTool(
        fn=search_knowledge_base,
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

    # -- OpenAI Agents SDK integration example ---------------------
    print("\n" + "-" * 70)
    print("OpenAI Agents SDK Integration (no API key needed for tool tests)")
    print("-" * 70)

    try:
        from agents import Agent, Runner, function_tool  # noqa: PLC0415

        # Decorate the wrapped search as an SDK function tool
        @function_tool
        def search_kb(query: str) -> str:
            """Search the knowledge base."""
            return wrapped_search(query=query)

        # Create an agent with the ACM-controlled tool
        agent = Agent(
            name="ResearchAssistant",
            instructions="You help search the knowledge base.",
            tools=[search_kb],
        )

        # Run the agent (will execute tools locally if no LLM API key)
        result = Runner.run_sync(
            agent,
            "Search for ACM protocol documentation",
        )
        # Just print we got here - actual LLM call requires API key
        print(f"   Agent created and Runner prepared: {len(result.new_items)} new items")

    except ImportError:
        print("   openai-agents package not installed. Install with: pip install openai-agents")
    except Exception as e:
        msg = (
            "Note: Full agent execution requires OpenAI API key. "
            f"Tool-level tests passed above. ({e})"
        )
        print(f"   {msg}")

    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == "__main__":
    main()
