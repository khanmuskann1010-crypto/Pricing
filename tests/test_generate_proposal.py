import json

import anthropic
import httpx2
import pytest

import generate_proposal
from generate_proposal import (
    ProposalGenerationError,
    _strip_json_fences,
    generate_mock_proposal,
    generate_proposal as gen,
)


def _request():
    return httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def _fake_message(text: str):
    return type("FakeMessage", (), {"content": [type("Block", (), {"text": text})()]})()


class FakeMessages:
    def __init__(self, responses):
        # responses: list of either a text string (success) or an Exception to raise
        self._responses = list(responses)
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return _fake_message(item)


class FakeClient:
    def __init__(self, responses):
        self.messages = FakeMessages(responses)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ('{"a": 1}', '{"a": 1}'),
        ('```json\n{"a": 1}\n```', '{"a": 1}'),
        ('```\n{"a": 1}\n```', '{"a": 1}'),
    ],
)
def test_strip_json_fences(raw, expected):
    assert _strip_json_fences(raw) == expected


def test_generate_proposal_parses_valid_json(monkeypatch):
    payload = {
        "situation_summary": "They need help hiring.",
        "recommended_services": [
            {"service_id": "svc_1", "service_name": "Search", "rationale": "fits", "indicative_price": "EUR 1000"}
        ],
        "next_step": "Book a call.",
        "gaps_to_confirm": [],
    }
    fake_client = FakeClient([json.dumps(payload)])
    monkeypatch.setattr(generate_proposal.anthropic, "Anthropic", lambda: fake_client)

    result = gen({"name": "Acme"}, {"services": []})

    assert result["situation_summary"] == "They need help hiring."
    assert result["recommended_services"][0]["service_id"] == "svc_1"
    assert fake_client.messages.calls == 1


def test_generate_proposal_fails_soft_on_bad_json(monkeypatch):
    fake_client = FakeClient(["not json at all"])
    monkeypatch.setattr(generate_proposal.anthropic, "Anthropic", lambda: fake_client)

    result = gen({"name": "Acme"}, {"services": []})

    assert result["recommended_services"] == []
    assert "raw_output" in result
    assert "not json at all" in result["raw_output"]
    assert any("not valid JSON" in g for g in result["gaps_to_confirm"])


def test_generate_proposal_retries_rate_limit_then_succeeds(monkeypatch):
    rate_limit = anthropic.RateLimitError(
        "slow down",
        response=httpx2.Response(status_code=429, request=_request()),
        body=None,
    )
    payload = {"situation_summary": "ok", "recommended_services": [], "next_step": "", "gaps_to_confirm": []}
    fake_client = FakeClient([rate_limit, json.dumps(payload)])
    monkeypatch.setattr(generate_proposal.anthropic, "Anthropic", lambda: fake_client)
    monkeypatch.setattr(generate_proposal, "call_with_retry", generate_proposal.call_with_retry)
    # avoid real sleeping between retries
    monkeypatch.setattr("retry_utils.time.sleep", lambda _: None)

    result = gen({"name": "Acme"}, {"services": []})

    assert result["situation_summary"] == "ok"
    assert fake_client.messages.calls == 2


def test_generate_proposal_does_not_retry_bad_request(monkeypatch):
    bad_request = anthropic.BadRequestError(
        "malformed",
        response=httpx2.Response(status_code=400, request=_request()),
        body=None,
    )
    fake_client = FakeClient([bad_request])
    monkeypatch.setattr(generate_proposal.anthropic, "Anthropic", lambda: fake_client)

    with pytest.raises(ProposalGenerationError, match="Bad request"):
        gen({"name": "Acme"}, {"services": []})

    assert fake_client.messages.calls == 1


def test_generate_proposal_wraps_authentication_error(monkeypatch):
    auth_error = anthropic.AuthenticationError(
        "invalid key",
        response=httpx2.Response(status_code=401, request=_request()),
        body=None,
    )
    fake_client = FakeClient([auth_error])
    monkeypatch.setattr(generate_proposal.anthropic, "Anthropic", lambda: fake_client)

    with pytest.raises(ProposalGenerationError, match="ANTHROPIC_API_KEY"):
        gen({"name": "Acme"}, {"services": []})


def test_generate_mock_proposal_makes_no_api_call(monkeypatch):
    def fail_if_called():
        raise AssertionError("mock mode must never touch the Anthropic client")

    monkeypatch.setattr(generate_proposal.anthropic, "Anthropic", fail_if_called)

    catalog = {
        "services": [
            {"id": "svc_1", "name": "Search", "base_price_eur": 5000, "price_notes": ""},
            {"id": "svc_2", "name": "Retainer", "base_price_eur": 0, "price_notes": "18% of salary"},
        ]
    }
    result = generate_mock_proposal({"name": "Acme"}, catalog)

    assert len(result["recommended_services"]) == 2
    assert result["recommended_services"][0]["service_id"] == "svc_1"
    assert "EUR 5,000" in result["recommended_services"][0]["indicative_price"]
    assert result["recommended_services"][1]["indicative_price"] == "18% of salary"
    assert "MOCK" in result["situation_summary"]
    assert "Acme" in result["situation_summary"]


def test_generate_mock_proposal_handles_empty_catalog():
    result = generate_mock_proposal({"name": "Acme"}, {"services": []})
    assert result["recommended_services"] == []
    assert "MOCK" in result["situation_summary"]
