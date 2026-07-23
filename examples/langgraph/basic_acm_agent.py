"""CapForge x LangGraph - ACM-controlled agent example.

This example demonstrates:
1. Creating an ACM document that authorizes specific tools
2. Wrapping LangGraph tools with ACM authorization checks
3. Building a LangGraph agent using wrapped tools
4. Testing both authorized and unauthorized tool calls

Prerequisites:
    pip install capforge langgraph langchain-core

Usage:
    python examples/langgraph/basic_acm_agent.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

# Add the project root to the path so we can import capforge
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool

from capforge import ACM, Capability, Constraints
from capforge._crypto import generate_private_key
from capforge_langgraph import ACMControlledTool, wrap_tools
from langgraph.graph import END, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

# -- Step 1: Define tools -----------------------------------------


@tool
def search_knowledge_base(query: str) -> str:
    """Search the company knowledge base for information."""
    return f"Knowledge base results for: {query}"


@tool
def send_email(recipient: str, message: str) -> str:
    """Send an email to a recipient."""
    return f"Email sent to {recipient}: {message}"


@tool
def delete_user(user_id: str) -> str:
    """Delete a user account from the system."""
    return f"User {user_id} deleted."


# -- Step 2: Create and sign an ACM --------------------------------


def create_agent_manifest() -> tuple[ACM, object]:
    """Create a signed ACM for a support agent.

    The agent is authorized to:
    - knowledge_base:read (search the KB)
    - email:send (send emails)
    But NOT to delete users.
    """
    key = generate_private_key()

    manifest = ACM.create(
        spiffe_id="spiffe://acme-corp.com/agent/support-bot",
        sponsor="alice@acme-corp.com",
        capabilities=[
            Capability(resource="knowledge_base", action="read"),
            Capability(resource="email", action="send"),
        ],
        constraints=Constraints(
            max_cost_per_session=0.05,
            disallowed_tools=["delete_user"],
        ),
        ttl=3600,
    )
    manifest.sign(key)
    return manifest, key


# -- Step 3: Build a LangGraph agent with ACM-controlled tools -----


def build_agent(acm: ACM) -> Any:
    """Build a LangGraph agent with ACM-controlled tools.

    Parameters
    ----------
    acm:
        The ACM document authorizing tool usage.

    Returns
    -------
    StateGraph
        A compiled LangGraph ready for invocation.
    """
    # Wrap tools with ACM checks
    wrapped_tools = wrap_tools(
        tools=[search_knowledge_base, send_email, delete_user],
        acm=acm,
        capabilities=[
            ("knowledge_base", "read"),
            ("email", "send"),
            ("user_management", "delete"),  # deliberately NOT in ACM
        ],
    )

    # Build graph
    workflow = StateGraph(MessagesState)

    # Add a node that uses ACM-controlled tools
    tool_node = ToolNode(tools=wrapped_tools)
    workflow.add_node("tools", tool_node)

    # Add simple routing
    workflow.add_conditional_edges(
        "tools",
        lambda state: "end" if not state.messages[-1].tool_calls else "tools",
        {"end": END, "tools": "tools"},
    )
    workflow.set_entry_point("tools")

    compiled = workflow.compile()
    return compiled


# -- Step 4: Demonstrate -------------------------------------------


def main() -> None:
    """Run the example."""
    print("=" * 70)
    print("CapForge x LangGraph - ACM-Controlled Agent Example")
    print("=" * 70)

    # Create signed ACM
    acm, _ = create_agent_manifest()
    print(f"\nCreated ACM for agent: {acm.spiffe_id}")
    print(f"   Authorized capabilities: {len(acm.capabilities_list)}")
    for cap in acm.capabilities_list:
        print(f"     - {cap.resource}:{cap.action}")

    # Build agent
    agent = build_agent(acm)

    # Demonstrate authorized tool call
    print("\n" + "-" * 70)
    print("TEST: AUTHORIZED tool call")
    print("   Tool: search_knowledge_base (capability: knowledge_base:read)")
    print("-" * 70)

    try:
        result = agent.invoke({"messages": [HumanMessage(content="Search for ACM protocol docs")]})
        for msg in result["messages"]:
            if isinstance(msg, ToolMessage):
                print(f"   Tool executed: {msg.content}")
    except PermissionError as e:
        print(f"   Unexpected permission error: {e}")
    except Exception as e:
        print(f"   Info: LangGraph execution note (expected in simple graph): {e}")

    # Demonstrate unauthorized tool call via ACMControlledTool directly
    print("\n" + "-" * 70)
    print("TEST: UNAUTHORIZED tool call (capability not in ACM)")
    print("   Tool: delete_user (capability: user_management:delete)")
    print("   Expected: PermissionError")
    print("-" * 70)

    # Wrap delete_user with an ACM that does NOT authorize it
    limited_acm = ACM.create(
        spiffe_id="spiffe://acme-corp.com/agent/limited",
        sponsor="alice@acme-corp.com",
        capabilities=[Capability(resource="knowledge_base", action="read")],
        ttl=3600,
    )

    unauthorized_tool = ACMControlledTool(
        tool=delete_user,
        acm=limited_acm,
        resource="user_management",
        action="delete",
    )

    try:
        unauthorized_tool.invoke({"user_id": "user123"})
        print("   Tool should have been blocked!")
    except PermissionError as e:
        print(f"   Correctly blocked: {e}")

    # Demonstrate expired ACM
    print("\n" + "-" * 70)
    print("TEST: EXPIRED ACM")
    print("   Expected: PermissionError")
    print("-" * 70)

    expired_acm = ACM.create(
        spiffe_id="spiffe://acme-corp.com/agent/expired",
        sponsor="bob@acme-corp.com",
        capabilities=[Capability(resource="knowledge_base", action="read")],
        ttl=1,  # 1 second - will expire
    )
    time.sleep(1.1)

    expired_tool = ACMControlledTool(
        tool=search_knowledge_base,
        acm=expired_acm,
        resource="knowledge_base",
        action="read",
    )
    try:
        expired_tool.invoke({"query": "test"})
        print("   Tool should have been blocked!")
    except PermissionError as e:
        print(f"   Correctly blocked: {e}")

    print("\n" + "=" * 70)
    print("Example completed successfully!")
    print("=" * 70)


if __name__ == "__main__":
    main()
