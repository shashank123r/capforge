"""Tests for the CapForge MCP adapter."""

from __future__ import annotations

import time

import pytest
from mcp.server.fastmcp import FastMCP

from capforge import ACM, Capability, Constraints, PolicyDecision
from capforge_mcp import ACMProtectedMCP, MCPPermissionError, acm_protected

# ── Fixtures ──────────────────────────────────────────────────────


@pytest.fixture
def valid_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[
            Capability(resource="email", action="send"),
            Capability(resource="database", action="read"),
            Capability(resource="weather", action="read"),
        ],
        ttl=3600,
    )


@pytest.fixture
def expired_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[Capability(resource="email", action="send")],
        ttl=1,
    )


@pytest.fixture
def budget_acm() -> ACM:
    return ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[Capability(resource="email", action="send")],
        constraints=Constraints(max_cost_per_session=0.05),
        ttl=3600,
    )


# ── acm_protected Decorator Tests ────────────────────────────────


class TestACMProtectedDecorator:
    """Tests for the ``acm_protected`` decorator."""

    def test_authorized_tool_executes(self, valid_acm: ACM) -> None:
        """An authorized tool should execute normally."""

        def send_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        wrapped = acm_protected(acm=valid_acm, resource="email", action="send")(send_email)

        result = wrapped(to="a@b.com", body="hello")
        assert result == "Sent to a@b.com: hello"

    def test_unauthorized_tool_raises(self, valid_acm: ACM) -> None:
        """A tool without the required capability should raise."""

        def delete_user(user_id: str) -> str:
            return f"Deleted {user_id}"

        wrapped = acm_protected(
            acm=valid_acm,
            resource="user_management",
            action="delete",
        )(delete_user)

        with pytest.raises(MCPPermissionError, match="ACM denied"):
            wrapped(user_id="123")

    def test_expired_acm_raises(self, expired_acm: ACM) -> None:
        """An expired ACM should raise."""

        def send_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        time.sleep(1.1)

        wrapped = acm_protected(acm=expired_acm, resource="email", action="send")(send_email)

        with pytest.raises(MCPPermissionError, match="expired"):
            wrapped(to="a@b.com", body="test")

    def test_preserves_function_metadata(self, valid_acm: ACM) -> None:
        """The decorator should preserve name, docstring, and annotations."""

        def send_email(to: str, body: str) -> str:
            """Send an email to a recipient."""
            return f"Sent to {to}: {body}"

        wrapped = acm_protected(acm=valid_acm, resource="email", action="send")(send_email)

        assert wrapped.__name__ == "send_email"
        assert wrapped.__doc__ == "Send an email to a recipient."
        # Annotations are strings when ``from __future__ import annotations`` is active
        assert wrapped.__annotations__ == {
            "to": "str",
            "body": "str",
            "return": "str",
        }

    def test_budget_exceeded_raises(self, budget_acm: ACM) -> None:
        """Exceeding the cost budget should raise."""

        def send_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        wrapped = acm_protected(
            acm=budget_acm,
            resource="email",
            action="send",
            cost=0.06,  # exceeds budget of 0.05
        )(send_email)

        with pytest.raises(MCPPermissionError) as exc_info:
            wrapped(to="a@b.com", body="expensive")
        assert "budget" in str(exc_info.value).lower()

    def test_blocked_tool_raises(self) -> None:
        """A disallowed tool should raise."""
        acm = ACM.create(
            spiffe_id="spiffe://acme.org/agent/bot",
            sponsor="dev@acme.org",
            capabilities=[Capability(resource="email", action="send")],
            constraints=Constraints(disallowed_tools=["send_email"]),
            ttl=3600,
        )

        def send_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        wrapped = acm_protected(
            acm=acm,
            resource="email",
            action="send",
            tool_name="send_email",
        )(send_email)

        with pytest.raises(MCPPermissionError, match="disallowed"):
            wrapped(to="a@b.com", body="test")

    def test_custom_tool_name(self, valid_acm: ACM) -> None:
        """The tool_name parameter overrides the function name."""

        def helper(to: str) -> str:
            return f"Email: {to}"

        wrapped = acm_protected(
            acm=valid_acm,
            resource="email",
            action="send",
            tool_name="custom_tool_name",
        )(helper)

        # Should still execute since capability exists
        result = wrapped(to="a@b.com")
        assert "Email: a@b.com" in result

    def test_mcpermissionerror_has_structured_data(self, valid_acm: ACM) -> None:
        """MCPPermissionError should provide structured error data."""

        def delete_user(user_id: str) -> str:
            return f"Deleted {user_id}"

        wrapped = acm_protected(
            acm=valid_acm,
            resource="user_management",
            action="delete",
        )(delete_user)

        with pytest.raises(MCPPermissionError) as exc_info:
            wrapped(user_id="123")

        error = exc_info.value
        assert error.tool_name is not None
        assert error.decision is not None
        assert not error.decision.allowed

        mcp_error = error.to_mcp_error
        assert mcp_error.get("code") == -32000
        data = mcp_error.get("data", {})
        assert data.get("tool") is not None
        assert data.get("constraint") is not None
        assert data.get("reason") is not None

    def test_with_mcp_tool_decorator(self, valid_acm: ACM) -> None:
        """Should work when stacked with @mcp.tool()."""

        mcp = FastMCP("TestServer")

        @mcp.tool()
        @acm_protected(acm=valid_acm, resource="email", action="send")
        def send_email(to: str, body: str) -> str:
            """Send an email."""
            return f"Sent to {to}: {body}"

        # The tool should be registered with preserved metadata
        result = send_email(to="a@b.com", body="hello")
        assert result == "Sent to a@b.com: hello"
        assert send_email.__name__ == "send_email"
        assert send_email.__doc__ == "Send an email."


# ── ACMProtectedMCP Tests ────────────────────────────────────────


class TestACMProtectedMCP:
    """Tests for the ``ACMProtectedMCP`` class."""

    def test_tool_registration(self, valid_acm: ACM) -> None:
        """ACMProtectedMCP should register ACM-protected tools."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)

        @mcp.tool(resource="email", action="send")
        def send_email(to: str, body: str) -> str:
            """Send an email."""
            return f"Sent to {to}: {body}"

        # The function should execute when authorized
        result = send_email(to="a@b.com", body="hello")
        assert result == "Sent to a@b.com: hello"

    def test_unauthorized_tool_raises(self, valid_acm: ACM) -> None:
        """ACMProtectedMCP should raise for unauthorized tools."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)

        @mcp.tool(resource="user_management", action="delete")
        def delete_user(user_id: str) -> str:
            """Delete a user."""
            return f"Deleted {user_id}"

        with pytest.raises(MCPPermissionError, match="ACM denied"):
            delete_user(user_id="123")

    def test_preserves_fastmcp_methods(self, valid_acm: ACM) -> None:
        """ACMProtectedMCP should delegate non-tool FastMCP methods."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)

        # Resource decorator should work
        @mcp.resource("greeting://{name}")  # type: ignore[untyped-decorator]
        def get_greeting(name: str) -> str:
            return f"Hello, {name}!"

        result = get_greeting(name="World")
        assert result == "Hello, World!"

    def test_multiple_tools_mixed_auth(self, valid_acm: ACM) -> None:
        """Multiple tools with different capabilities should work correctly."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)

        @mcp.tool(resource="email", action="send")
        def send_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        @mcp.tool(resource="database", action="read")
        def query_database(query: str) -> str:
            return f"Query result: {query}"

        @mcp.tool(resource="user_management", action="delete")
        def delete_user(user_id: str) -> str:
            return f"Deleted {user_id}"

        # Authorized tools
        assert send_email(to="a@b.com", body="hi") == "Sent to a@b.com: hi"
        assert query_database(query="SELECT *") == "Query result: SELECT *"

        # Unauthorized tool
        with pytest.raises(MCPPermissionError):
            delete_user(user_id="admin")

    def test_with_metadata(self, valid_acm: ACM) -> None:
        """Tool function metadata should be preserved through ACMProtectedMCP."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)

        @mcp.tool(resource="email", action="send")
        def send_email(to: str, body: str) -> str:
            """Send an email to a recipient."""
            return f"Sent to {to}: {body}"

        assert send_email.__name__ == "send_email"
        assert send_email.__doc__ == "Send an email to a recipient."
        assert "to" in send_email.__annotations__
        assert "body" in send_email.__annotations__

    def test_run_method_delegation(self, valid_acm: ACM) -> None:
        """ACMProtectedMCP.run() should exist and delegate to FastMCP."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)
        # Just verify the method exists and is callable
        assert hasattr(mcp, "run")
        assert callable(mcp.run)

    def test_getattr_delegation(self, valid_acm: ACM) -> None:
        """Unknown attributes should delegate to the FastMCP instance."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)
        # FastMCP has 'name' attribute
        assert hasattr(mcp, "run")


# ── Integration Tests ────────────────────────────────────────────


class TestMCPIntegration:
    """End-to-end integration scenarios."""

    def test_authorized_request(self, valid_acm: ACM) -> None:
        """A fully authorized request should succeed."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)

        @mcp.tool(resource="email", action="send")
        def send_email(to: str, body: str) -> str:
            """Send an email."""
            return f"Sent to {to}: {body}"

        result = send_email(to="user@example.com", body="Hello!")
        assert result == "Sent to user@example.com: Hello!"

    def test_unauthorized_request(self, valid_acm: ACM) -> None:
        """A request for an unauthorized capability should fail."""
        mcp = ACMProtectedMCP("TestServer", acm=valid_acm)

        @mcp.tool(resource="admin", action="delete_all")
        def admin_delete() -> str:
            """Delete everything (unauthorized)."""
            return "Deleted everything!"

        with pytest.raises(MCPPermissionError, match="not authorized"):
            admin_delete()

    def test_expired_manifest(self, expired_acm: ACM) -> None:
        """An expired ACM should deny all tool requests."""
        time.sleep(1.1)
        mcp = ACMProtectedMCP("TestServer", acm=expired_acm)

        @mcp.tool(resource="email", action="send")
        def send_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        with pytest.raises(MCPPermissionError, match="expired"):
            send_email(to="a@b.com", body="test")

    def test_blocked_tool(self) -> None:
        """A tool on the disallowed_tools list should be blocked."""
        acm = ACM.create(
            spiffe_id="spiffe://acme.org/agent/bot",
            sponsor="dev@acme.org",
            capabilities=[Capability(resource="email", action="send")],
            constraints=Constraints(disallowed_tools=["send_email"]),
            ttl=3600,
        )
        mcp = ACMProtectedMCP("TestServer", acm=acm)

        @mcp.tool(resource="email", action="send")
        def send_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        with pytest.raises(MCPPermissionError, match="disallowed"):
            send_email(to="a@b.com", body="spam")

    def test_budget_exceeded(self) -> None:
        """Exceeding the session cost budget should be blocked."""
        acm = ACM.create(
            spiffe_id="spiffe://acme.org/agent/bot",
            sponsor="dev@acme.org",
            capabilities=[Capability(resource="email", action="send")],
            constraints=Constraints(max_cost_per_session=0.05),
            ttl=3600,
        )
        mcp = ACMProtectedMCP("TestServer", acm=acm)

        @mcp.tool(resource="email", action="send", cost=0.10)
        def expensive_email(to: str, body: str) -> str:
            return f"Sent to {to}: {body}"

        with pytest.raises(MCPPermissionError):
            expensive_email(to="a@b.com", body="expensive")


class TestMCPPermissionError:
    """Tests for the MCPPermissionError class."""

    def test_default_behavior(self) -> None:
        """MCPPermissionError should be raised and catchable as PermissionError."""

        decision = PolicyDecision(
            allowed=False,
            reason="Test reason",
            failed_constraint="test_constraint",
        )
        error = MCPPermissionError(result=decision, tool_name="test_tool")

        assert isinstance(error, PermissionError)
        assert "ACM denied" in str(error)
        assert error.tool_name == "test_tool"
        assert error.decision == decision
