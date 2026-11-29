"""A polite HTTP client for SEC endpoints.

The SEC asks automated clients to send a User-Agent with a contact address and to stay
under 10 requests per second. This client requires the User-Agent, spaces requests by a
configured minimum interval, and retries rate-limit and server errors with backoff (D2).
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable

import httpx
from dotenv import load_dotenv

from footnote.config import ROOT

RETRYABLE = {429, 500, 502, 503, 504}


class MissingUserAgentError(RuntimeError):
    """Raised when SEC_USER_AGENT is not set or has no contact address."""


def user_agent_from_env() -> str:
    """Read SEC_USER_AGENT from the environment, loading .env first if present."""
    load_dotenv(ROOT / ".env", override=False)
    value = os.environ.get("SEC_USER_AGENT", "").strip().strip('"')
    if not value or "@" not in value or "example.com" in value:
        raise MissingUserAgentError(
            "Set SEC_USER_AGENT in .env, for example "
            '"your-project-name your-email@example.com" (see .env.example).'
        )
    return value


class SecClient:
    def __init__(
        self,
        user_agent: str,
        min_seconds_between_requests: float = 0.25,
        max_retries: int = 5,
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not user_agent or "@" not in user_agent:
            raise MissingUserAgentError("A User-Agent with a contact address is required.")
        self.min_interval = min_seconds_between_requests
        self.max_retries = max_retries
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self._client = httpx.Client(
            headers={"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"},
            timeout=timeout_seconds,
            transport=transport,
            follow_redirects=True,
        )

    def _wait_for_slot(self) -> None:
        if self._last_request is None:
            return
        elapsed = self._clock() - self._last_request
        if elapsed < self.min_interval:
            self._sleep(self.min_interval - elapsed)

    def get_bytes(self, url: str) -> bytes:
        """GET a URL and return the raw response body, retrying retryable errors."""
        for attempt in range(self.max_retries + 1):
            self._wait_for_slot()
            response = self._client.get(url)
            self._last_request = self._clock()
            if response.status_code == 200:
                return response.content
            if response.status_code in RETRYABLE and attempt < self.max_retries:
                self._sleep(_backoff_seconds(response, attempt))
                continue
            response.raise_for_status()
            raise httpx.HTTPStatusError(
                f"Unexpected status {response.status_code} for {url}",
                request=response.request,
                response=response,
            )
        raise RuntimeError("unreachable")

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> SecClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _backoff_seconds(response: httpx.Response, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After", "")
    if retry_after.isdigit():
        return float(retry_after)
    return float(min(60, 2**attempt))
