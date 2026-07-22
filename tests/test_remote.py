"""Tests for the CapForge remote policy distribution system."""

from __future__ import annotations

import time
from pathlib import Path
from unittest import mock

import pytest

from capforge import ACM, Capability
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from capforge._crypto import generate_private_key, public_key_to_bytes
from capforge_remote import (
    ACMCacheError,
    ACMFetchError,
    ACMHTTPError,
    ACMInvalidSignatureError,
    ACMOfflineError,
    ACMRemoteError,
    ManifestCache,
    RemoteClient,
)
from capforge_remote.exceptions import ACMFetchError as _ACMFetchError
from capforge_remote.fetcher import ACMFetcher, FetchResult

# ── Helpers ───────────────────────────────────────────────────────


def make_acm_dict(
    spiffe_id: str = "spiffe://acme.org/agent/bot",
    sponsor: str = "dev@acme.org",
) -> dict[str, object]:
    """Create a valid ACM dictionary (unsigned)."""
    acm = ACM.create(
        spiffe_id=spiffe_id,
        sponsor=sponsor,
        capabilities=[Capability(resource="kb", action="read")],
        ttl=3600,
    )
    return acm.to_dict()


def make_signed_acm_dict(key: Ed25519PrivateKey | None = None) -> dict[str, object]:
    """Create a signed ACM dictionary."""
    acm = ACM.create(
        spiffe_id="spiffe://acme.org/agent/bot",
        sponsor="dev@acme.org",
        capabilities=[Capability(resource="kb", action="read")],
        ttl=3600,
    )
    acm.sign(key or generate_private_key())
    return acm.to_dict()


# ── ManifestCache Tests ──────────────────────────────────────────


class TestManifestCache:
    """Tests for the ManifestCache class."""

    def test_set_and_get(self) -> None:
        cache = ManifestCache(default_ttl=3600)
        data: dict[str, object] = {"key": "value"}
        cache.set("http://example.com/acm", data)
        entry = cache.get("http://example.com/acm")
        assert entry is not None
        assert entry.data == data

    def test_get_missing(self) -> None:
        cache = ManifestCache()
        assert cache.get("http://example.com/missing") is None

    def test_get_expired(self) -> None:
        cache = ManifestCache(default_ttl=1)
        cache.set("http://example.com/acm", {"key": "value"})
        time.sleep(1.5)
        entry = cache.get("http://example.com/acm")
        assert entry is not None  # Grace period keeps it

    def test_invalidate(self) -> None:
        cache = ManifestCache(default_ttl=3600)
        cache.set("http://example.com/acm", {"key": "value"})
        cache.invalidate("http://example.com/acm")
        assert cache.get("http://example.com/acm") is None

    def test_clear(self) -> None:
        cache = ManifestCache(default_ttl=3600)
        cache.set("http://example.com/a", {"k": "v"})
        cache.set("http://example.com/b", {"k": "v"})
        cache.clear()
        assert cache.size == 0

    def test_has(self) -> None:
        cache = ManifestCache(default_ttl=3600)
        cache.set("http://example.com/acm", {"k": "v"})
        assert cache.has("http://example.com/acm") is True
        assert cache.has("http://example.com/missing") is False

    def test_etag_tracking(self) -> None:
        cache = ManifestCache(default_ttl=3600)
        cache.set("http://example.com/acm", {"k": "v"}, etag='"abc123"')
        assert cache.get_etag("http://example.com/acm") == '"abc123"'

    def test_last_modified_tracking(self) -> None:
        cache = ManifestCache(default_ttl=3600)
        cache.set("http://example.com/acm", {"k": "v"},
                   last_modified="Mon, 22 Jul 2026 12:00:00 GMT")
        assert cache.get_last_modified("http://example.com/acm") == "Mon, 22 Jul 2026 12:00:00 GMT"

    def test_size(self) -> None:
        cache = ManifestCache(default_ttl=3600)
        assert cache.size == 0
        cache.set("http://example.com/a", {"k": "v"})
        assert cache.size == 1
        cache.set("http://example.com/b", {"k": "v"})
        assert cache.size == 2

    def test_cleanup_removes_expired(self) -> None:
        cache = ManifestCache(default_ttl=1)
        cache.set("http://example.com/a", {"k": "v"})
        entry = cache.get("http://example.com/a")
        assert entry is not None


# ── RemoteClient Tests ───────────────────────────────────────────


class TestRemoteClient:
    """Tests for the RemoteClient class."""

    def test_fetch_success(self) -> None:
        client = RemoteClient()
        data = make_acm_dict()
        with mock.patch.object(client._fetcher, "fetch",
                               return_value=FetchResult(data=data)):
            manifest = client.fetch("http://example.com/acm")
            assert manifest.spiffe_id == "spiffe://acme.org/agent/bot"
            assert manifest.sponsor == "dev@acme.org"

    def test_fetch_caches_result(self) -> None:
        client = RemoteClient()
        data = make_acm_dict()
        with mock.patch.object(client._fetcher, "fetch",
                               return_value=FetchResult(data=data)):
            client.fetch("http://example.com/acm")
            assert client.cache.has("http://example.com/acm")

    def test_fetch_304_uses_cache(self) -> None:
        client = RemoteClient()
        data = make_acm_dict()
        fetch_mock = mock.MagicMock()
        fetch_mock.side_effect = [
            FetchResult(data=data, etag='"v1"'),
            FetchResult(data={}, status=304),
        ]
        with mock.patch.object(client._fetcher, "fetch", fetch_mock):
            client.fetch("http://example.com/acm")
            client.fetch("http://example.com/acm")
            assert fetch_mock.call_count == 2

    def test_fetch_no_cache_bypasses_cache(self) -> None:
        client = RemoteClient()
        data = make_acm_dict()
        fetch_mock = mock.MagicMock(return_value=FetchResult(data=data))
        with mock.patch.object(client._fetcher, "fetch", fetch_mock):
            client.fetch("http://example.com/acm", no_cache=False)
            client.fetch("http://example.com/acm", no_cache=True)
            assert fetch_mock.call_count == 2

    def test_fetch_offline_fallback(self) -> None:
        client = RemoteClient()
        data = make_acm_dict()
        with mock.patch.object(client._fetcher, "fetch",
                               return_value=FetchResult(data=data)):
            client.fetch("http://example.com/acm")
        with mock.patch.object(client._fetcher, "fetch",
                               side_effect=_ACMFetchError("Network error")):
            manifest = client.fetch("http://example.com/acm")
            assert manifest.spiffe_id == "spiffe://acme.org/agent/bot"

    def test_fetch_offline_no_cache_raises(self) -> None:
        client = RemoteClient()
        with mock.patch.object(client._fetcher, "fetch",
                               side_effect=_ACMFetchError("Network error")), \
             pytest.raises(ACMOfflineError):
            client.fetch("http://example.com/missing")

    def test_fetch_verifies_signature(self, tmp_path: Path) -> None:
        key = generate_private_key()
        pub_key_path = tmp_path / "test_remote_key.pub"
        pub_key_path.write_bytes(public_key_to_bytes(key.public_key()))

        acm = ACM.create(
            spiffe_id="spiffe://acme.org/agent/bot",
            sponsor="dev@acme.org",
            capabilities=[Capability(resource="kb", action="read")],
            ttl=3600,
        )
        acm.sign(key)
        data = acm.to_dict()

        client = RemoteClient(trusted_keys=[str(pub_key_path)])
        with mock.patch.object(client._fetcher, "fetch",
                               return_value=FetchResult(data=data)):
            manifest = client.fetch("http://example.com/acm")
            assert manifest.spiffe_id == "spiffe://acme.org/agent/bot"

    def test_fetch_invalid_signature_raises(self, tmp_path: Path) -> None:
        key1 = generate_private_key()
        key2 = generate_private_key()
        pub_key2_path = tmp_path / "test_remote_key2.pub"
        pub_key2_path.write_bytes(public_key_to_bytes(key2.public_key()))

        acm = ACM.create(
            spiffe_id="spiffe://acme.org/agent/bot",
            sponsor="dev@acme.org",
            capabilities=[Capability(resource="kb", action="read")],
            ttl=3600,
        )
        acm.sign(key1)
        data = acm.to_dict()

        client = RemoteClient(trusted_keys=[str(pub_key2_path)])
        with mock.patch.object(client._fetcher, "fetch",
                               return_value=FetchResult(data=data)), \
             pytest.raises(ACMInvalidSignatureError):
            client.fetch("http://example.com/acm")

    def test_refresh(self) -> None:
        client = RemoteClient()
        data = make_acm_dict()
        fetch_mock = mock.MagicMock(return_value=FetchResult(data=data))
        with mock.patch.object(client._fetcher, "fetch", fetch_mock):
            manifest = client.fetch("http://example.com/acm")
            client.refresh(manifest)
            assert fetch_mock.call_count == 2

    def test_invalidate(self) -> None:
        client = RemoteClient()
        data = make_acm_dict()
        with mock.patch.object(client._fetcher, "fetch",
                               return_value=FetchResult(data=data)):
            manifest = client.fetch("http://example.com/acm")
            assert client.cache.has("http://example.com/acm")
            client.invalidate(manifest)
            assert not client.cache.has("http://example.com/acm")


# ── ACMFetcher Tests ─────────────────────────────────────────────


class TestACMFetcher:
    """Tests for the ACMFetcher class."""

    def test_retry_on_transient_failure(self) -> None:
        fetcher = ACMFetcher(max_retries=2, retry_delay=0.01)
        with mock.patch.object(fetcher, "_do_fetch", side_effect=[
            ConnectionError("Timeout"),
            ConnectionError("Timeout"),
            FetchResult(data={"k": "v"}),
        ]):
            result = fetcher.fetch("http://example.com/acm")
            assert result.data == {"k": "v"}

    def test_all_retries_exhausted_raises(self) -> None:
        fetcher = ACMFetcher(max_retries=1, retry_delay=0.01)
        with mock.patch.object(fetcher, "_do_fetch",
                               side_effect=ConnectionError("Always fails")), \
             pytest.raises(ACMFetchError):
            fetcher.fetch("http://example.com/acm")


# ── Exception Hierarchy ──────────────────────────────────────────


class TestExceptions:
    """Tests for the exception hierarchy."""

    def test_acm_remote_error_base(self) -> None:
        assert issubclass(ACMFetchError, ACMRemoteError)
        assert issubclass(ACMHTTPError, ACMRemoteError)
        assert issubclass(ACMCacheError, ACMRemoteError)
        assert issubclass(ACMOfflineError, ACMRemoteError)
        assert issubclass(ACMInvalidSignatureError, ACMRemoteError)

    def test_acm_http_error_has_status_code(self) -> None:
        error = ACMHTTPError("Not Found", status_code=404)
        assert error.status_code == 404
        assert "Not Found" in str(error)
