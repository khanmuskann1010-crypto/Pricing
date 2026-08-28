"""
Step 1: Research the prospect company.

MVP scope: fetch and lightly parse their public website (homepage + an
About/Team page if we can find one). No LinkedIn/Crunchbase scraping yet —
that's a v2 addition once this loop proves useful.
"""

import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ProposalResearchBot/0.1)"}
ABOUT_PATTERNS = re.compile(r"(about|team|company|who-we-are)", re.I)


def _clean_text(soup: BeautifulSoup, limit: int = 4000) -> str:
    for tag in soup(["script", "style", "nav", "footer", "svg"]):
        tag.decompose()
    text = " ".join(soup.get_text(separator=" ").split())
    return text[:limit]


def _find_about_link(soup: BeautifulSoup, base_url: str) -> str | None:
    for a in soup.find_all("a", href=True):
        label = f"{a.get_text()} {a['href']}"
        if ABOUT_PATTERNS.search(label):
            return urljoin(base_url, a["href"])
    return None


def research_company(name: str, url: str, user_notes: str = "") -> dict:
    """
    Returns a plain dict with whatever context we could gather.
    Fails soft: if scraping breaks, we still return the user notes so
    the pipeline doesn't hard-stop on a bad URL.
    """
    result = {
        "name": name,
        "url": url,
        "user_notes": user_notes,
        "homepage_text": "",
        "about_text": "",
        "domain": urlparse(url).netloc if url else "",
        "fetch_error": None,
    }

    if not url:
        return result

    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        result["homepage_text"] = _clean_text(soup)

        about_url = _find_about_link(soup, url)
        if about_url:
            about_resp = requests.get(about_url, headers=HEADERS, timeout=10)
            about_resp.raise_for_status()
            about_soup = BeautifulSoup(about_resp.text, "html.parser")
            result["about_text"] = _clean_text(about_soup, limit=2500)

    except requests.RequestException as e:
        result["fetch_error"] = str(e)

    return result


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) < 3:
        print("Usage: python research.py <company_name> <url> [notes]")
        sys.exit(1)

    name, url = sys.argv[1], sys.argv[2]
    notes = sys.argv[3] if len(sys.argv) > 3 else ""
    print(json.dumps(research_company(name, url, notes), indent=2))
