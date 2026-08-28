"""
Shared retry/backoff helpers used by both the HTTP research step
(research.py) and the Claude API call (generate_proposal.py).

Kept in one place so both network dependencies fail the same way:
transient errors (timeouts, connection resets, 429, 5xx) get a few
quick retries with jittered exponential backoff; anything else
(4xx, bad input, auth errors) fails immediately instead of wasting
time retrying something that will never succeed.
"""

import random
import time
from typing import Callable, TypeVar

import requests

T = TypeVar("T")

DEFAULT_MAX_RETRIES = 3
DEFAULT_BASE_DELAY = 1.0
DEFAULT_MAX_DELAY = 20.0


def _sleep_backoff(attempt: int, base_delay: float, max_delay: float) -> None:
    delay = min(base_delay * (2**attempt) + random.uniform(0, 0.5), max_delay)
    time.sleep(delay)


def requests_session_with_retries(
    total: int = DEFAULT_MAX_RETRIES,
    backoff_factor: float = 0.75,
) -> requests.Session:
    """A requests.Session that auto-retries connection errors and 429/5xx."""
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    retry = Retry(
        total=total,
        connect=total,
        read=total,
        status=total,
        backoff_factor=backoff_factor,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET", "HEAD"),
        raise_on_status=False,
    )
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def call_with_retry(
    fn: Callable[[], T],
    *,
    is_retryable: Callable[[Exception], bool],
    max_retries: int = DEFAULT_MAX_RETRIES,
    base_delay: float = DEFAULT_BASE_DELAY,
    max_delay: float = DEFAULT_MAX_DELAY,
    on_retry: Callable[[int, Exception], None] | None = None,
) -> T:
    """
    Call fn() and retry on retryable exceptions with exponential backoff.

    fn            -- zero-arg callable to invoke
    is_retryable  -- predicate deciding whether an exception should be retried
    on_retry      -- optional callback(attempt, exception) for logging/UX
    """
    last_exception: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - re-raised below if not retryable
            if not is_retryable(e) or attempt == max_retries:
                raise
            last_exception = e
            if on_retry:
                on_retry(attempt + 1, e)
            _sleep_backoff(attempt, base_delay, max_delay)

    # Unreachable, but keeps type checkers happy.
    raise last_exception  # type: ignore[misc]
