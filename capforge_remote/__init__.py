"""CapForge Remote — Remote policy distribution for ACM manifests.

Fetch, cache, verify, and refresh Agent Capability Manifests from
remote HTTP servers. Supports ETag caching, offline fallback,
automatic signature verification, and configurable retry policies.

Basic usage::

    from capforge_remote import RemoteClient

    client = RemoteClient(trusted_keys=["root.pub"])
    manifest = client.fetch("https://policy.company.com/acm/agent-42")
    manifest.check(resource="email", action="send")
"""

from __future__ import annotations

from capforge_remote.cache import CachedManifest, ManifestCache
from capforge_remote.client import RemoteClient
from capforge_remote.exceptions import (
    ACMCacheError,
    ACMFetchError,
    ACMHTTPError,
    ACMInvalidSignatureError,
    ACMOfflineError,
    ACMRemoteError,
)
from capforge_remote.fetcher import ACMFetcher, FetchResult

__all__: list[str] = [
    "ACMCacheError",
    "ACMFetchError",
    "ACMFetcher",
    "ACMHTTPError",
    "ACMInvalidSignatureError",
    "ACMOfflineError",
    "ACMRemoteError",
    "CachedManifest",
    "FetchResult",
    "ManifestCache",
    "RemoteClient",
]
