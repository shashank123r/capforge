"""Remote ACM client — fetch, cache, verify, and refresh manifests.

The ``RemoteClient`` class handles HTTP retrieval, caching, signature
verification, ETag-based conditional requests, and offline fallback.
"""

from __future__ import annotations

from typing import Any

from capforge import ACM
from capforge_remote.cache import ManifestCache
from capforge_remote.exceptions import (
    ACMCacheError,
    ACMFetchError,
    ACMInvalidSignatureError,
    ACMOfflineError,
)
from capforge_remote.fetcher import ACMFetcher


class RemoteClient:
    """Client for fetching, caching, and refreshing remote ACM manifests.

    Parameters
    ----------
    fetcher:
        Optional ``ACMFetcher`` instance. Uses defaults if not provided.
    cache:
        Optional ``ManifestCache`` instance. Creates one with defaults
        if not provided.
    trusted_keys:
        Optional list of trusted public keys. If provided, every fetched
        manifest is automatically verified against these keys.
        Each key can be a PEM file path (``str`` or ``Path``) or an
        ``Ed25519PublicKey`` instance.

    Example
    -------
        >>> from capforge_remote import RemoteClient
        >>>
        >>> client = RemoteClient(trusted_keys=["root.pub"])
        >>> manifest = client.fetch("https://policy.company.com/acm/agent-42")
        >>> manifest.check(resource="email", action="send")
    """

    def __init__(
        self,
        fetcher: ACMFetcher | None = None,
        cache: ManifestCache | None = None,
        trusted_keys: list[Any] | None = None,
    ) -> None:
        self._fetcher = fetcher or ACMFetcher()
        self._cache = cache or ManifestCache()
        self._trusted_keys: list[Any] | None = trusted_keys

    # ── Public Fetch API ─────────────────────────────────────────

    def fetch(
        self,
        url: str,
        *,
        trusted_keys: list[Any] | None = None,
        no_cache: bool = False,
        verify: bool = True,
    ) -> ACM:
        """Fetch an ACM manifest from a URL.

        Parameters
        ----------
        url:
            The URL to fetch the manifest from.
        trusted_keys:
            Override trusted keys for this specific fetch.
            Falls back to client's ``trusted_keys`` if not provided.
        no_cache:
            If True, bypass the cache and force a fresh fetch.
        verify:
            If True (default), verify the signature after fetching.

        Returns
        -------
        ACM
            The fetched and verified ACM manifest.

        Raises
        ------
        ACMOfflineError
            If no network is available and no cached version exists.
        ACMInvalidSignatureError
            If the fetched manifest fails signature verification.
        """
        effective_keys = trusted_keys if trusted_keys is not None else self._trusted_keys

        # Check cache first (unless bypassed)
        cached = None if no_cache else self._cache.get(url)

        # Prepare conditional request headers
        etag = None
        last_modified = None
        if cached:
            etag = cached.etag
            last_modified = cached.last_modified

        # Attempt fetch
        try:
            result = self._fetcher.fetch(url, etag=etag, last_modified=last_modified)
        except ACMFetchError as e:
            # Offline fallback: serve from cache if available
            if cached is not None:
                loaded = ACM.load(cached.data)
                # Tag the manifest so refresh() and invalidate() work
                loaded._source_url = url
                loaded._cache = self._cache
                return loaded
            raise ACMOfflineError(
                f"Cannot fetch {url} and no cached manifest available: {e}"
            ) from e

        # 304 Not Modified — use cached version
        if result.status == 304 and cached is not None:
            loaded = ACM.load(cached.data)
            loaded._source_url = url
            loaded._cache = self._cache
            return loaded

        # Parse and validate the response data
        if not result.data:
            raise ACMFetchError(f"Empty response from {url}")

        loaded = ACM.load(result.data)

        # Automatic signature verification
        if verify and effective_keys:
            try:
                loaded.verify(trusted_keys=effective_keys)
            except Exception as e:
                raise ACMInvalidSignatureError(
                    f"Signature verification failed for {url}: {e}"
                ) from e

        # Store in cache with response metadata
        ttl = self._compute_ttl(loaded)
        self._cache.set(
            url,
            data=result.data,
            etag=result.etag,
            last_modified=result.last_modified,
            ttl=ttl,
        )

        # Tag the manifest for refresh()/invalidate()
        loaded._source_url = url
        loaded._cache = self._cache

        return loaded

    async def fetch_async(
        self,
        url: str,
        *,
        trusted_keys: list[Any] | None = None,
        no_cache: bool = False,
        verify: bool = True,
    ) -> ACM:
        """Async fetch of an ACM manifest.

        Same behaviour as ``fetch()`` but uses the async HTTP fetcher.
        """
        effective_keys = trusted_keys if trusted_keys is not None else self._trusted_keys

        cached = None if no_cache else self._cache.get(url)

        etag = None
        last_modified = None
        if cached:
            etag = cached.etag
            last_modified = cached.last_modified

        try:
            result = await self._fetcher.fetch_async(url, etag=etag, last_modified=last_modified)
        except ACMFetchError as e:
            if cached is not None:
                loaded = ACM.load(cached.data)
                loaded._source_url = url
                loaded._cache = self._cache
                return loaded
            raise ACMOfflineError(
                f"Cannot fetch {url} and no cached manifest available: {e}"
            ) from e

        if result.status == 304 and cached is not None:
            loaded = ACM.load(cached.data)
            loaded._source_url = url
            loaded._cache = self._cache
            return loaded

        if not result.data:
            raise ACMFetchError(f"Empty response from {url}")

        loaded = ACM.load(result.data)

        if verify and effective_keys:
            try:
                loaded.verify(trusted_keys=effective_keys)
            except Exception as e:
                raise ACMInvalidSignatureError(
                    f"Signature verification failed for {url}: {e}"
                ) from e

        ttl = self._compute_ttl(loaded)
        self._cache.set(
            url,
            data=result.data,
            etag=result.etag,
            last_modified=result.last_modified,
            ttl=ttl,
        )

        loaded._source_url = url
        loaded._cache = self._cache

        return loaded

    # ── Cache Management ─────────────────────────────────────────

    def refresh(self, manifest: ACM) -> ACM:
        """Refresh a manifest by re-fetching from its source URL.

        Parameters
        ----------
        manifest:
            An ACM instance previously obtained via ``fetch()`` or
            ``fetch_async()``. Must have a ``_source_url`` attribute.

        Returns
        -------
        ACM
            The refreshed (or cached) manifest.

        Raises
        ------
        ACMCacheError
            If the manifest was not obtained via ``fetch()``.
        """
        url = getattr(manifest, "_source_url", None)
        if url is None:
            raise ACMCacheError("Cannot refresh: manifest has no source URL.")

        return self.fetch(url, no_cache=True)

    def invalidate(self, manifest: ACM) -> None:
        """Invalidate the cached version of a manifest.

        Parameters
        ----------
        manifest:
            An ACM instance previously obtained via ``fetch()`` or
            ``fetch_async()``. Must have a ``_source_url`` attribute.
        """
        url = getattr(manifest, "_source_url", None)
        if url is not None:
            self._cache.invalidate(url)

    # ── Properties ───────────────────────────────────────────────

    @property
    def cache(self) -> ManifestCache:
        """The underlying cache instance."""
        return self._cache

    # ── Internal Helpers ─────────────────────────────────────────

    @staticmethod
    def _compute_ttl(manifest: ACM) -> int:
        """Compute a cache TTL based on the manifest's expiration.

        Uses the ACM's remaining validity as the TTL, clamped
        between 60 seconds (minimum) and 86400 seconds (maximum).
        """
        if manifest.is_expired():
            return 60

        # Estimate TTL from expires_at
        if manifest.expires_at:
            from datetime import UTC, datetime

            remaining = (
                manifest.expires_at.replace(tzinfo=UTC) - datetime.now(UTC)
            ).total_seconds()
            return max(60, min(int(remaining), 86400))

        return 300  # default
