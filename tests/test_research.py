from types import SimpleNamespace

import pytest
import requests

import research
from research import _is_fetchable, _normalize_url, research_company


def _fake_response(html: str) -> SimpleNamespace:
    return SimpleNamespace(text=html)


def test_normalize_url_adds_scheme():
    assert _normalize_url("acme.com") == "https://acme.com"


def test_normalize_url_keeps_existing_scheme():
    assert _normalize_url("http://acme.com") == "http://acme.com"


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://acme.com", True),
        ("http://acme.com", True),
        ("javascript:alert(1)", False),
        ("file:///etc/passwd", False),
        ("ftp://acme.com", False),
        ("not a url", False),
    ],
)
def test_is_fetchable(url, expected):
    assert _is_fetchable(url) is expected


def test_research_company_no_url_returns_empty_result():
    result = research_company("Acme", "", "some notes")
    assert result["fetch_error"] is None
    assert result["homepage_text"] == ""
    assert result["user_notes"] == "some notes"


def test_research_company_rejects_unfetchable_scheme():
    result = research_company("Acme", "javascript:alert(1)")
    assert result["fetch_error"] is not None
    assert result["homepage_text"] == ""


def test_research_company_follows_same_domain_about_link(monkeypatch):
    homepage_html = '<html><body><a href="/about">About us</a>Homepage content</body></html>'
    about_html = "<html><body>About page content</body></html>"

    calls = []

    def fake_fetch(session, url):
        calls.append(url)
        if url == "https://acme.com":
            return _fake_response(homepage_html)
        if url == "https://acme.com/about":
            return _fake_response(about_html)
        raise AssertionError(f"unexpected fetch: {url}")

    monkeypatch.setattr(research, "_fetch", fake_fetch)

    result = research_company("Acme", "https://acme.com")

    assert "Homepage content" in result["homepage_text"]
    assert "About page content" in result["about_text"]
    assert result["fetch_error"] is None
    assert calls == ["https://acme.com", "https://acme.com/about"]


def test_research_company_ignores_cross_domain_about_link(monkeypatch):
    homepage_html = '<html><body><a href="https://other.com/about">About</a>Homepage</body></html>'

    def fake_fetch(session, url):
        assert url == "https://acme.com"
        return _fake_response(homepage_html)

    monkeypatch.setattr(research, "_fetch", fake_fetch)

    result = research_company("Acme", "https://acme.com")

    assert result["about_text"] == ""


def test_research_company_fails_soft_on_connection_error(monkeypatch):
    def fake_fetch(session, url):
        raise requests.exceptions.ConnectionError("boom")

    monkeypatch.setattr(research, "_fetch", fake_fetch)

    result = research_company("Acme", "https://acme.com", "backup notes")

    assert result["fetch_error"] == "boom"
    assert result["user_notes"] == "backup notes"
