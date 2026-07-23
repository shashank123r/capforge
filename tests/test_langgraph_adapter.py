"""Tests for the CapForge LangGraph adapter."""

from __future__ import annotations

import time

import pytest
from langchain_core.tools import BaseTool, tool

from capforge import ACM, Capability
from capforge_langgraph import ACMControlledTool, wrap_tools

# ── Fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def valid_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[
            Capability(resource="kb", action="read"),
            Capability(resource="email", action="send"),
        ],
        ttl=3600,
    )


@pytest.fixture
def expired_acm() -> ACM:
    """Create an ACM that expires immediately."""
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[Capability(resource="kb", action="read")],
        ttl=1,
    )


@pytest.fixture
def search_tool() -> BaseTool:
    @tool
    def search(query: str) -> str:
        """Search the knowledge base."""
        return f"Results: {query}"

    return search


@pytest.fixture
def email_tool() -> BaseTool:
    @tool
    def send_email(recipient: str, message: str) -> str:
        """Send an email."""
        return f"Sent to {recipient}: {message}"

    return send_email


@pytest.fixture
def delete_tool() -> BaseTool:
    @tool
    def delete_user(user_id: str) -> str:
        """Delete a user."""
        return f"Deleted {user_id}"

    return delete_user


# ── ACMControlledTool Tests ──────────────────────────────────────


class TestACMControlledTool:
    """Basic ACM-controlled tool wrapping behaviour."""

    def test_authorized_tool_executes(self, valid_acm: ACM, search_tool: BaseTool) -> None:
        wrapped = ACMControlledTool(
            tool=search_tool,
            acm=valid_acm,
            resource="kb",
            action="read",
        )
        result = wrapped.invoke({"query": "hello"})
        assert "Results: hello" in result

    def test_unauthorized_tool_raises(self, valid_acm: ACM, delete_tool: BaseTool) -> None:
        wrapped = ACMControlledTool(
            tool=delete_tool,
            acm=valid_acm,
            resource="user_management",
            action="delete",
        )
        with pytest.raises(PermissionError, match="ACM denied"):
            wrapped.invoke({"user_id": "123"})

    def test_expired_acm_raises(self, expired_acm: ACM, search_tool: BaseTool) -> None:
        time.sleep(1.1)  # ensure TTL expires
        wrapped = ACMControlledTool(
            tool=search_tool,
            acm=expired_acm,
            resource="kb",
            action="read",
        )
        with pytest.raises(PermissionError, match="expired"):
            wrapped.invoke({"query": "test"})

    def test_preserves_tool_metadata(self, valid_acm: ACM, search_tool: BaseTool) -> None:
        wrapped = ACMControlledTool(
            tool=search_tool,
            acm=valid_acm,
            resource="kb",
            action="read",
        )
        assert wrapped.name == search_tool.name
        assert wrapped.description == search_tool.description


class TestWrapTools:
    """wrap_tools utility behaviour."""

    def test_wraps_multiple_tools(
        self,
        valid_acm: ACM,
        search_tool: BaseTool,
        email_tool: BaseTool,
    ) -> None:
        tools = [search_tool, email_tool]
        capabilities = [("kb", "read"), ("email", "send")]
        wrapped = wrap_tools(tools, valid_acm, capabilities)

        assert len(wrapped) == 2
        assert wrapped[0].name == "search"
        assert wrapped[1].name == "send_email"

    def test_authorized_calls_succeed(
        self,
        valid_acm: ACM,
        search_tool: BaseTool,
        email_tool: BaseTool,
    ) -> None:
        tools = [search_tool, email_tool]
        capabilities = [("kb", "read"), ("email", "send")]
        wrapped = wrap_tools(tools, valid_acm, capabilities)

        result1 = wrapped[0].invoke({"query": "test"})
        assert "Results: test" in result1

        result2 = wrapped[1].invoke({"recipient": "a@b.com", "message": "hi"})
        assert "Sent to a@b.com: hi" in result2

    def test_mismatched_lengths_raises(
        self,
        valid_acm: ACM,
        search_tool: BaseTool,
        email_tool: BaseTool,
    ) -> None:
        with pytest.raises(ValueError, match="must match"):
            wrap_tools(
                [search_tool, email_tool],
                valid_acm,
                [("kb", "read")],  # only 1 capability for 2 tools
            )

    def test_empty_tools_list(
        self,
        valid_acm: ACM,
    ) -> None:
        wrapped = wrap_tools([], valid_acm, [])
        assert wrapped == []


class TestIntegration:
    """End-to-end integration scenarios."""

    def test_mixed_authorization(
        self,
        valid_acm: ACM,
        search_tool: BaseTool,
        email_tool: BaseTool,
        delete_tool: BaseTool,
    ) -> None:
        """Tools with authorized capabilities succeed, unauthorized ones fail."""
        tools = [search_tool, email_tool, delete_tool]
        capabilities = [
            ("kb", "read"),  # authorized
            ("email", "send"),  # authorized
            ("user_management", "delete"),  # NOT authorized
        ]
        wrapped = wrap_tools(tools, valid_acm, capabilities)

        # Authorized tools should work
        result = wrapped[0].invoke({"query": "info"})
        assert "Results: info" in result

        result = wrapped[1].invoke({"recipient": "a@b.com", "message": "hello"})
        assert "Sent to a@b.com: hello" in result

        # Unauthorized tool should fail
        with pytest.raises(PermissionError):
            wrapped[2].invoke({"user_id": "admin"})

    def test_tool_invocation_with_empty_args(self, valid_acm: ACM) -> None:
        @tool
        def ping() -> str:
            """Simple ping tool."""
            return "pong"

        wrapped = ACMControlledTool(
            tool=ping,
            acm=valid_acm,
            resource="system",
            action="ping",
        )
        # This should fail with PermissionError because "system:ping" is
        # not in valid_acm's capabilities (which has "kb:read" and "email:send")
        with pytest.raises(PermissionError):
            wrapped.invoke({})
