"""In-memory cache for remote ACM manifests.

Supports TTL-based expiration, ETag/Last-Modified tracking for
conditional HTTP requests, and offline fallback.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any


@dataclass
class CachedManifest:
    """A cached ACM manifest with metadata.

    Attributes
    ----------
    data:
        The raw ACM document as a dictionary.
    etag:
        Optional ETag header value for conditional requests.
    last_modified:
        Optional Last-Modified header value.
    cached_at:
        Unix timestamp when this entry was cached.
    expires_at:
        Unix timestamp when this cache entry expires.
    """

    data: dict[str, Any]
    etag: str | None = None
    last_modified: str | None = None
    cached_at: float = 0.0
    expires_at: float = 0.0


class ManifestCache:
    """In-memory cache for ACM manifests.

    Parameters
    ----------
    default_ttl:
        Default TTL in seconds for cache entries.
        Individual entries may override this via their ACM's ``expires_at``.
    cleanup_interval:
        How often (in seconds) to scan for expired entries.
        Set to 0 to disable automatic cleanup.
    """

    def __init__(
        self,
        default_ttl: int = 300,
        cleanup_interval: int = 60,
    ) -> None:
        self._default_ttl = default_ttl
        self._cleanup_interval = cleanup_interval
        self._entries: dict[str, CachedManifest] = {}
        self._last_cleanup: float = 0.0

    def get(self, url: str) -> CachedManifest | None:
        """Get a cached manifest by URL.

        Returns None if not cached or expired (beyond TTL + grace period).
        Does NOT remove expired entries — use ``cleanup()`` for that.
        """
        entry = self._entries.get(url)
        if entry is None:
            return None

        now = time.time()
        # Entry is still valid within its TTL
        if now < entry.expires_at:
            return entry

        # Entry is past TTL but within grace period (10% extra) — still serve
        grace = (entry.expires_at - entry.cached_at) * 0.1
        if now < entry.expires_at + max(grace, 30.0):
            return entry

        return None

    def set(
        self,
        url: str,
        data: dict[str, Any],
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        ttl: int | None = None,
    ) -> CachedManifest:
        """Store a manifest in the cache.

        Parameters
        ----------
        url:
            The manifest URL (cache key).
        data:
            The raw ACM document dictionary.
        etag:
            Optional ETag for conditional HTTP requests.
        last_modified:
            Optional Last-Modified for conditional HTTP requests.
        ttl:
            Optional TTL override. Uses ``default_ttl`` if not provided.

        Returns
        -------
        CachedManifest
            The created cache entry.
        """
        now = time.time()
        effective_ttl = float(ttl or self._default_ttl)

        entry = CachedManifest(
            data=data,
            etag=etag,
            last_modified=last_modified,
            cached_at=now,
            expires_at=now + effective_ttl,
        )
        self._entries[url] = entry

        # Periodic cleanup
        if self._cleanup_interval > 0 and now - self._last_cleanup > self._cleanup_interval:
            self.cleanup()

        return entry

    def get_etag(self, url: str) -> str | None:
        """Get the ETag for a cached URL, if available."""
        entry = self._entries.get(url)
        if entry is None:
            return None
        # Only return ETag if the entry hasn't expired
        if time.time() >= entry.expires_at:
            return None
        return entry.etag

    def get_last_modified(self, url: str) -> str | None:
        """Get the Last-Modified for a cached URL, if available."""
        entry = self._entries.get(url)
        if entry is None:
            return None
        if time.time() >= entry.expires_at:
            return None
        return entry.last_modified

    def invalidate(self, url: str) -> None:
        """Remove a specific URL from the cache."""
        self._entries.pop(url, None)

    def clear(self) -> None:
        """Clear all cached entries."""
        self._entries.clear()

    def cleanup(self) -> int:
        """Remove all expired entries beyond their grace period.

        Returns the number of entries removed.
        """
        now = time.time()
        self._last_cleanup = now
        expired: list[str] = []
        for url, entry in self._entries.items():
            grace = (entry.expires_at - entry.cached_at) * 0.1
            if now >= entry.expires_at + max(grace, 30.0):
                expired.append(url)

        for url in expired:
            del self._entries[url]
        return len(expired)

    def has(self, url: str) -> bool:
        """Check if a URL is in the cache and not expired."""
        return self.get(url) is not None

    @property
    def size(self) -> int:
        """Number of entries currently in the cache."""
        return len(self._entries)

    def __contains__(self, url: str) -> bool:
        return self.has(url)
