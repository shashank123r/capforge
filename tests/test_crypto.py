"""Tests for Ed25519 cryptographic signing and verification."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from capforge._crypto import (
    canonical_json,
    generate_private_key,
    load_private_key,
    load_public_key,
    sign,
    sign_dict,
    verify,
    verify_dict,
    write_key_pair,
)
from capforge._exceptions import ACMSignatureError


@pytest.fixture
def private_key() -> Ed25519PrivateKey:
    return generate_private_key()


@pytest.fixture
def public_key(private_key: Ed25519PrivateKey) -> Ed25519PublicKey:
    return private_key.public_key()


@pytest.fixture
def sample_acm_dict() -> dict[str, object]:
    return {
        "acm_version": "1.0",
        "agent": {"spiffe_id": "spiffe://example.org/agent/test"},
        "human_sponsor": "dev@example.org",
        "capabilities": [{"resource": "kb", "action": "read"}],
        "issuer": "spiffe://example.org/user/dev",
        "expires_at": "2027-01-01T00:00:00Z",
    }


class TestCanonicalJSON:
    """Canonical JSON serialisation behaviour."""

    def test_removes_signature_field(self) -> None:
        doc: dict[str, object] = {"signature": "abc123", "key": "value"}
        canon = canonical_json(doc)
        assert b"signature" not in canon

    def test_sorts_keys(self) -> None:
        doc: dict[str, object] = {"z": "last", "a": "first", "m": "middle"}
        canon = canonical_json(doc)
        decoded = canon.decode()
        a_pos = decoded.index('"a"')
        m_pos = decoded.index('"m"')
        z_pos = decoded.index('"z"')
        assert a_pos < m_pos < z_pos

    def test_no_whitespace(self) -> None:
        doc: dict[str, object] = {"a": 1, "b": 2}
        canon = canonical_json(doc)
        assert b" " not in canon
        assert b"\n" not in canon

    def test_compact_separators(self) -> None:
        doc: dict[str, object] = {"a": [1, 2, 3]}
        canon = canonical_json(doc)
        assert b'":[' in canon

    def test_roundtrip(self, sample_acm_dict: dict[str, object]) -> None:
        key = generate_private_key()
        pub = key.public_key()
        sig = sign_dict(sample_acm_dict, key)
        assert isinstance(sig, str)
        assert len(sig) > 0
        result = verify_dict(sample_acm_dict, sig, pub)
        assert result is True


class TestKeyGeneration:
    """Key generation and serialization behaviour."""

    def test_generates_valid_key(self, private_key: Ed25519PrivateKey) -> None:
        assert isinstance(private_key, Ed25519PrivateKey)

    def test_public_key_matches(
        self, private_key: Ed25519PrivateKey, public_key: Ed25519PublicKey
    ) -> None:
        assert isinstance(public_key, Ed25519PublicKey)
        sig = sign(b"test message", private_key)
        assert verify(b"test message", sig, public_key)

    def test_key_serialization_roundtrip(self, tmp_path: Path) -> None:
        key = generate_private_key()
        write_key_pair(key, path_prefix=str(tmp_path / "test-key"))

        priv_path = str(tmp_path / "test-key.pem")
        pub_path = str(tmp_path / "test-key.pub")

        loaded_priv = load_private_key(priv_path)
        loaded_pub = load_public_key(pub_path)

        sig = sign(b"roundtrip test", loaded_priv)
        assert verify(b"roundtrip test", sig, loaded_pub)

    def test_write_key_pair(self, tmp_path: Path) -> None:
        key = generate_private_key()
        prefix = str(tmp_path / "key")
        priv_path, pub_path = write_key_pair(key, path_prefix=prefix)

        assert Path(priv_path).exists()
        assert Path(pub_path).exists()

        loaded_priv = load_private_key(priv_path)
        loaded_pub = load_public_key(pub_path)
        sig = sign(b"file test", loaded_priv)
        assert verify(b"file test", sig, loaded_pub)


class TestSignAndVerify:
    """Signing and verification behaviour."""

    def test_sign_roundtrip(
        self,
        sample_acm_dict: dict[str, object],
        private_key: Ed25519PrivateKey,
        public_key: Ed25519PublicKey,
    ) -> None:
        sig = sign_dict(sample_acm_dict, private_key)
        assert verify_dict(sample_acm_dict, sig, public_key)

    def test_verify_bad_signature(
        self,
        sample_acm_dict: dict[str, object],
        public_key: Ed25519PublicKey,
    ) -> None:
        with pytest.raises(ACMSignatureError):
            verify_dict(sample_acm_dict, "aW52YWxpZC1iYXNlNjQ=", public_key)

    def test_verify_wrong_key(self, sample_acm_dict: dict[str, object]) -> None:
        key1 = generate_private_key()
        key2 = generate_private_key()
        sig = sign_dict(sample_acm_dict, key1)
        with pytest.raises(ACMSignatureError):
            verify_dict(sample_acm_dict, sig, key2.public_key())

    def test_tampered_content(
        self,
        sample_acm_dict: dict[str, object],
        private_key: Ed25519PrivateKey,
        public_key: Ed25519PublicKey,
    ) -> None:
        orig_sig = sign_dict(sample_acm_dict, private_key)
        tampered = dict(sample_acm_dict)
        tampered["human_sponsor"] = "hacker@evil.com"
        with pytest.raises(ACMSignatureError):
            verify_dict(tampered, orig_sig, public_key)

    def test_signature_added_to_dict(
        self,
        sample_acm_dict: dict[str, object],
        private_key: Ed25519PrivateKey,
    ) -> None:
        """Sign and add signature — canonicalisation should exclude it."""
        sig = sign_dict(sample_acm_dict, private_key)
        signed_dict = {**sample_acm_dict, "signature": sig}

        canon1 = canonical_json(sample_acm_dict)
        canon2 = canonical_json(signed_dict)
        assert canon1 == canon2
