"""
Step 1: Research the prospect company.

MVP scope: fetch and lightly parse their public website (homepage + an
About/Team page if we can find one). No LinkedIn/Crunchbase scraping yet -
that's a v2 addition once this loop proves useful.

Hardened for reliability:
- Retries transient network errors (timeouts, connection resets, 5xx)
- Rejects non-http(s) URLs before making a request (file://, javascript:, etc.)
- Only follows the About-page link if it stays on the prospect's own domain
- Always fails soft: a broken URL never stops the pipeline, it just means
  the proposal step gets less context and says so in "gaps to confirm"
"""

import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

from retry_utils import call_with_retry, requests_session_with_retries

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ProposalResearchBot/0.1)"}
ABOUT_PATTERNS = re.compile(r"(about|team|company|who-we-are)", re.I)
REQUEST_TIMEOUT = 10
ALLOWED_SCHEMES = {"http", "https"}


def _normalize_url(url: str) -> str:
    """Add a scheme if the user typed a bare domain like 'acme.com'."""
    url = url.strip()
    if url and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url):
        url = f"https://{url}"
    return url


def _is_fetchable(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ALLOWED_SCHEMES and bool(parsed.netloc)


def _clean_text(soup: BeautifulSoup, limit: int = 4000) -> str:
    for tag in soup(["script", "style", "nav", "footer", "svg", "noscript"]):
        tag.decompose()
    text = " ".join(soup.get_text(separator=" ").split())
    return text[:limit]


def _find_about_link(soup: BeautifulSoup, base_url: str) -> str | None:
    """Find an About/Team link, but only if it stays on the same domain."""
    base_domain = urlparse(base_url).netloc
    for a in soup.find_all("a", href=True):
        label = f"{a.get_text()} {a['href']}"
        if not ABOUT_PATTERNS.search(label):
            continue
        candidate = urljoin(base_url, a["href"])
        if urlparse(candidate).netloc == base_domain and _is_fetchable(candidate):
            return candidate
    return None


def _fetch(session: requests.Session, url: str) -> requests.Response:
    def do_request():
        resp = session.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return resp

    def is_retryable(e: Exception) -> bool:
        if isinstance(e, requests.exceptions.HTTPError):
            status = e.response.status_code if e.response is not None else None
            return status is not None and (status == 429 or status >= 500)
        return isinstance(e, (requests.exceptions.ConnectionError, requests.exceptions.Timeout))

    return call_with_retry(do_request, is_retryable=is_retryable)


def research_company(name: str, url: str, user_notes: str = "") -> dict:
    """
    Returns a plain dict with whatever context we could gather.
    Fails soft: if scraping breaks, we still return the user notes so
    the pipeline doesn't hard-stop on a bad URL.
    """
    normalized_url = _normalize_url(url) if url else ""

    result = {
        "name": name,
        "url": normalized_url,
        "user_notes": user_notes,
        "homepage_text": "",
        "about_text": "",
        "domain": urlparse(normalized_url).netloc if normalized_url else "",
        "fetch_error": None,
    }

    if not normalized_url:
        return result

    if not _is_fetchable(normalized_url):
        result["fetch_error"] = f"'{url}' is not a fetchable http(s) URL."
        return result

    session = requests_session_with_retries(total=0)  # call_with_retry handles retries

    try:
        resp = _fetch(session, normalized_url)
        soup = BeautifulSoup(resp.text, "html.parser")
        result["homepage_text"] = _clean_text(soup)

        about_url = _find_about_link(soup, normalized_url)
        if about_url:
            try:
                about_resp = _fetch(session, about_url)
                about_soup = BeautifulSoup(about_resp.text, "html.parser")
                result["about_text"] = _clean_text(about_soup, limit=2500)
            except requests.RequestException:
                # About page failing isn't fatal -- we still have the homepage.
                pass

    except requests.RequestException as e:
        result["fetch_error"] = str(e)

    return result


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) < 3:
        print("Usage: python research.py <company_name> <url> [notes]")
        sys.exit(1)

    company_name, company_url = sys.argv[1], sys.argv[2]
    notes = sys.argv[3] if len(sys.argv) > 3 else ""
    print(json.dumps(research_company(company_name, company_url, notes), indent=2))
