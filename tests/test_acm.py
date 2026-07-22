"""Tests for the ACM class — create, load, save, sign, verify, delegate,
capability lookup, temporal checks.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from capforge import ACM, Capability, Constraints
from capforge._crypto import generate_private_key
from capforge._exceptions import ACMExpiredError, ACMInvalidError, ACMSignatureError


class TestACMCreate:
    """ACM.create() factory behaviour."""

    def test_minimal(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://example.org/agent/bot",
            sponsor="dev@example.org",
            capabilities=[Capability(resource="ping", action="execute")],
        )
        assert manifest.spiffe_id == "spiffe://example.org/agent/bot"
        assert manifest.sponsor == "dev@example.org"
        assert len(manifest.capabilities_list) == 1
        assert manifest.acm_version == "1.0"
        assert manifest.signature is None
        assert manifest.is_valid()

    def test_with_all_options(self) -> None:
        constraints = Constraints(
            max_cost_per_session=0.05,
            disallowed_tools=["delete_user"],
        )
        caps = [
            Capability(resource="kb", action="read"),
            Capability(resource="tickets", action="write"),
        ]
        meta = {"env": "staging"}
        manifest = ACM.create(
            spiffe_id="spiffe://acme.org/agent/support",
            sponsor="alice@acme.org",
            capabilities=caps,
            constraints=constraints,
            ttl=7200,
            metadata=meta,
            model="gpt-5",
            provider="openai",
        )
        assert manifest.spiffe_id == "spiffe://acme.org/agent/support"
        assert manifest.sponsor == "alice@acme.org"
        assert len(manifest.capabilities_list) == 2
        assert manifest.constraints_obj is not None
        assert manifest.constraints_obj.max_cost_per_session == 0.05
        assert manifest.metadata == meta
        assert manifest.agent_model == "gpt-5"
        assert manifest.agent_provider == "openai"

    def test_custom_issuer(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="x", action="y")],
            issuer="spiffe://org/user/alice",
        )
        assert manifest.issuer == "spiffe://org/user/alice"

    def test_custom_not_before(self) -> None:
        future = datetime.now(UTC) + timedelta(hours=2)
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="x", action="y")],
            not_before=future,
            ttl=3600 * 3,
        )
        assert manifest.not_before is not None
        assert manifest.not_before > datetime.now(UTC)
        assert not manifest.is_valid()


class TestACMValidation:
    """Structural validation via ACM.load."""

    def test_rejects_wrong_version(self) -> None:
        data = {
            "acm_version": "0.9",
            "agent": {"spiffe_id": "spiffe://x/x"},
            "human_sponsor": "x",
            "capabilities": [{"resource": "x", "action": "y"}],
            "issuer": "spiffe://x/x",
            "expires_at": "2026-12-01T00:00:00Z",
        }
        with pytest.raises(ValidationError):
            ACM.load(data)

    def test_rejects_empty_capabilities(self) -> None:
        data = {
            "acm_version": "1.0",
            "agent": {"spiffe_id": "spiffe://x/x"},
            "human_sponsor": "x",
            "capabilities": [],
            "issuer": "spiffe://x/x",
            "expires_at": "2026-12-01T00:00:00Z",
        }
        with pytest.raises(ValidationError):
            ACM.load(data)


class TestACMLoadSave:
    """ACM.load() and ACM.save() behaviour."""

    def test_save_and_load_roundtrip(self, tmp_path: pytest.TempPathFactory) -> None:
        path = tmp_path / "manifest.json"
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        manifest.save(str(path))
        assert path.exists()

        loaded = ACM.load(str(path))
        assert loaded.spiffe_id == manifest.spiffe_id
        assert loaded.sponsor == manifest.sponsor
        assert len(loaded.capabilities_list) == len(manifest.capabilities_list)
        assert loaded.acm_version == manifest.acm_version

    def test_save_returns_json(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        json_str = manifest.save()
        assert isinstance(json_str, str)
        data = json.loads(json_str)
        assert data["agent"]["spiffe_id"] == "spiffe://org/agent/bot"

    def test_load_from_dict(self) -> None:
        data = {
            "acm_version": "1.0",
            "agent": {"spiffe_id": "spiffe://x/x"},
            "human_sponsor": "x",
            "capabilities": [{"resource": "x", "action": "y"}],
            "issuer": "spiffe://x/x",
            "expires_at": "2030-01-01T00:00:00Z",
        }
        manifest = ACM.load(data)
        assert manifest.spiffe_id == "spiffe://x/x"
        assert manifest.is_valid()

    def test_to_dict(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
            metadata={"key": "value"},
        )
        d = manifest.to_dict()
        assert d["agent"]["spiffe_id"] == "spiffe://org/agent/bot"
        assert d["metadata"] == {"key": "value"}


class TestACMSignAndVerify:
    """ACM.sign() and ACM.verify() behaviour."""

    def test_sign_with_key_object(self) -> None:
        key = generate_private_key()
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        manifest.sign(key)
        assert manifest.signature is not None
        manifest.verify(trusted_keys=[key.public_key()])

    def test_sign_and_verify_roundtrip(self, tmp_path: pytest.TempPathFactory) -> None:
        key = generate_private_key()
        pub = key.public_key()

        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        manifest.sign(key)

        json_path = tmp_path / "signed.json"
        manifest.save(str(json_path))

        loaded = ACM.load(str(json_path))
        loaded.verify(trusted_keys=[pub])

    def test_verify_temporal_only(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        manifest.verify()

    def test_verify_expired_fails(self) -> None:
        expired = {
            "acm_version": "1.0",
            "agent": {"spiffe_id": "spiffe://x/x"},
            "human_sponsor": "x",
            "capabilities": [{"resource": "x", "action": "y"}],
            "issuer": "spiffe://x/x",
            "expires_at": "2020-01-01T00:00:00Z",
        }
        manifest = ACM.load(expired)
        with pytest.raises(ACMExpiredError):
            manifest.verify()

    def test_verify_wrong_key_fails(self) -> None:
        key1 = generate_private_key()
        key2 = generate_private_key()

        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        manifest.sign(key1)

        with pytest.raises(ACMSignatureError):
            manifest.verify(trusted_keys=[key2.public_key()])

    def test_verify_no_signature_with_trusted_keys_raises(self) -> None:
        key = generate_private_key()
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        with pytest.raises(ACMSignatureError):
            manifest.verify(trusted_keys=[key.public_key()])

    def test_chaining(self) -> None:
        key = generate_private_key()
        manifest = ACM.create(
            spiffe_id="spiffe://org/agent/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        ).sign(key)
        assert manifest.signature is not None
        manifest.verify(trusted_keys=[key.public_key()])


class TestACMDelegate:
    """ACM.delegate() behaviour."""

    def test_delegate_subset_capabilities(self) -> None:
        parent = ACM.create(
            spiffe_id="spiffe://org/parent",
            sponsor="dev@org.com",
            capabilities=[
                Capability(resource="kb", action="read"),
                Capability(resource="kb", action="write"),
            ],
        )
        child = parent.delegate(
            child_spiffe_id="spiffe://org/child",
            capabilities=[Capability(resource="kb", action="read")],
        )
        assert child.spiffe_id == "spiffe://org/child"
        assert len(child.capabilities_list) == 1
        assert child.capabilities_list[0].resource == "kb"
        assert child.capabilities_list[0].action == "read"

    def test_delegate_inherits_sponsor(self) -> None:
        parent = ACM.create(
            spiffe_id="spiffe://org/parent",
            sponsor="alice@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        child = parent.delegate(
            child_spiffe_id="spiffe://org/child",
            capabilities=[Capability(resource="kb", action="read")],
        )
        assert child.sponsor == "alice@org.com"

    def test_delegate_builds_chain(self) -> None:
        parent = ACM.create(
            spiffe_id="spiffe://org/parent",
            sponsor="alice@org.com",
            capabilities=[Capability(resource="kb", action="read")],
            issuer="spiffe://org/alice",
        )
        child = parent.delegate(
            child_spiffe_id="spiffe://org/child",
            capabilities=[Capability(resource="kb", action="read")],
        )
        assert child.delegation_chain == ["spiffe://org/alice"]

    def test_delegate_appends_to_existing_chain(self) -> None:
        parent_data = {
            "acm_version": "1.0",
            "agent": {"spiffe_id": "spiffe://org/parent"},
            "human_sponsor": "alice@org.com",
            "capabilities": [{"resource": "kb", "action": "read"}],
            "delegation_chain": ["spiffe://org/root", "spiffe://org/middle"],
            "issuer": "spiffe://org/middle",
            "expires_at": "2030-01-01T00:00:00Z",
        }
        parent = ACM.load(parent_data)
        child = parent.delegate(
            child_spiffe_id="spiffe://org/child",
            capabilities=[Capability(resource="kb", action="read")],
        )
        assert child.delegation_chain == [
            "spiffe://org/root",
            "spiffe://org/middle",
            "spiffe://org/middle",
        ]

    def test_delegate_rejects_unknown_capability(self) -> None:
        parent = ACM.create(
            spiffe_id="spiffe://org/parent",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        with pytest.raises(ACMInvalidError):
            parent.delegate(
                child_spiffe_id="spiffe://org/child",
                capabilities=[Capability(resource="db", action="delete")],
            )

    def test_delegate_and_sign(self) -> None:
        key = generate_private_key()
        parent = ACM.create(
            spiffe_id="spiffe://org/parent",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        parent.sign(key)

        child = parent.delegate(
            child_spiffe_id="spiffe://org/child",
            capabilities=[Capability(resource="kb", action="read")],
            key=key,
        )
        assert child.signature is not None
        child.verify(trusted_keys=[key.public_key()])


class TestACMCapabilityLookup:
    """ACM capability lookup methods."""

    def test_has_capability_found(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/bot",
            sponsor="dev@org.com",
            capabilities=[
                Capability(resource="kb", action="read"),
                Capability(resource="tickets", action="write"),
            ],
        )
        assert manifest.has_capability("kb", "read")
        assert manifest.has_capability("tickets", "write")

    def test_has_capability_not_found(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        assert not manifest.has_capability("kb", "write")
        assert not manifest.has_capability("db", "read")

    def test_get_capability_found(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        cap = manifest.get_capability("kb", "read")
        assert cap is not None
        assert cap.resource == "kb"
        assert cap.action == "read"

    def test_get_capability_not_found(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        assert manifest.get_capability("db", "read") is None


class TestACMTemporal:
    """ACM temporal validity methods."""

    def test_is_valid_returns_true(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        assert manifest.is_valid()

    def test_is_valid_returns_false_for_expired(self) -> None:
        data = {
            "acm_version": "1.0",
            "agent": {"spiffe_id": "spiffe://x/x"},
            "human_sponsor": "x",
            "capabilities": [{"resource": "x", "action": "y"}],
            "issuer": "spiffe://x/x",
            "expires_at": "2020-01-01T00:00:00Z",
        }
        manifest = ACM.load(data)
        assert not manifest.is_valid()
        assert manifest.is_expired()

    def test_repr(self) -> None:
        manifest = ACM.create(
            spiffe_id="spiffe://org/bot",
            sponsor="dev@org.com",
            capabilities=[Capability(resource="kb", action="read")],
        )
        r = repr(manifest)
        assert "ACM(" in r
        assert "spiffe_id=" in r
        assert "valid" in r
        assert "unsigned" in r
