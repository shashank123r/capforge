"""HTTP fetcher for remote ACM manifests.

Supports ETag/Last-Modified conditional requests, configurable retry
with exponential backoff, timeouts, and async fetching.
"""

from __future__ import annotations

import json as json_module
import time
from dataclasses import dataclass
from typing import Any
from urllib.request import Request, urlopen

from capforge_remote.exceptions import ACMFetchError, ACMHTTPError


@dataclass
class FetchResult:
    """Result of an HTTP fetch operation.

    Attributes
    ----------
    data:
        The parsed JSON document.
    etag:
        The ETag response header, if present.
    last_modified:
        The Last-Modified response header, if present.
    status:
        HTTP status code.
    """

    data: dict[str, Any]
    etag: str | None = None
    last_modified: str | None = None
    status: int = 200


class ACMFetcher:
    """HTTP fetcher for remote ACM manifests.

    Parameters
    ----------
    timeout:
        HTTP request timeout in seconds.
    max_retries:
        Maximum number of retry attempts on transient failures.
    retry_delay:
        Base delay in seconds between retries (exponential backoff).
    user_agent:
        User-Agent header value.
    """

    def __init__(
        self,
        timeout: float = 10.0,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        user_agent: str = "CapForgeRemote/0.4.0",
    ) -> None:
        self._timeout = timeout
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._user_agent = user_agent

    def fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
    ) -> FetchResult:
        """Fetch an ACM manifest from a URL.

        Parameters
        ----------
        url:
            The URL to fetch.
        etag:
            Optional ETag for conditional request (If-None-Match).
        last_modified:
            Optional Last-Modified for conditional request (If-Modified-Since).

        Returns
        -------
        FetchResult
            The fetched document with response metadata.

        Raises
        ------
        ACMHTTPError
            If the server returns a non-200 status.
        ACMFetchError
            If all retry attempts fail.
        """
        last_error: Exception | None = None

        for attempt in range(self._max_retries + 1):
            try:
                return self._do_fetch(url, etag=etag, last_modified=last_modified)
            except ACMHTTPError:
                raise
            except Exception as e:
                last_error = e
                if attempt < self._max_retries:
                    delay = self._retry_delay * (2 ** attempt)
                    time.sleep(delay)

        raise ACMFetchError(
            f"Failed to fetch ACM from {url} after {self._max_retries + 1} attempts: {last_error}"
        )

    async def fetch_async(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
    ) -> FetchResult:
        """Async fetch of an ACM manifest from a URL.

        Falls back to the synchronous implementation using
        ``asyncio.to_thread`` for compatibility.
        """
        import asyncio

        return await asyncio.to_thread(
            self.fetch, url, etag=etag, last_modified=last_modified
        )

    def _do_fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
    ) -> FetchResult:
        """Internal: perform a single HTTP request."""

        req = Request(url, method="GET")
        req.add_header("User-Agent", self._user_agent)
        req.add_header("Accept", "application/json")

        # Conditional headers
        if etag:
            req.add_header("If-None-Match", etag)
        if last_modified:
            req.add_header("If-Modified-Since", last_modified)

        try:
            with urlopen(req, timeout=self._timeout) as resp:
                status = resp.status
                body = resp.read().decode("utf-8")

                # 304 Not Modified — no new data
                if status == 304:
                    return FetchResult(
                        data={},
                        status=status,
                    )

                response_etag = resp.headers.get("ETag")
                response_lm = resp.headers.get("Last-Modified")

                data = json_module.loads(body)
                return FetchResult(
                    data=data,
                    etag=response_etag,
                    last_modified=response_lm,
                    status=status,
                )

        except ACMHTTPError:
            raise
        except Exception as e:
            raise ACMFetchError(f"HTTP request to {url} failed: {e}") from e
