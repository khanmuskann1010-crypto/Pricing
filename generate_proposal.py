"""
Step 2: Turn (research + service catalog) into a draft proposal.

Requires: pip install anthropic
Requires: ANTHROPIC_API_KEY set in your environment.

MVP scope: rules-based pricing lives in service_catalog.json - the model's
job is to (a) match the prospect to the right service(s), (b) apply your
stated pricing_rules, and (c) write the prose. It is explicitly told not
to invent prices outside your catalog.

Uses Claude Opus - this is a client-facing, revenue-relevant document
where reasoning quality on the pricing match matters more than raw
throughput, so it isn't worth trading down for speed/cost the way a
high-volume classification task would be.
"""

import json
import os

import anthropic

from retry_utils import call_with_retry

MODEL = os.environ.get("PROPOSAL_MODEL", "claude-opus-5")
MAX_TOKENS = 2000

SYSTEM_PROMPT = """You are a proposal-drafting assistant for a B2B services company.

You will be given:
1. Research notes on a prospect company
2. The company's service catalog and pricing rules (JSON)

Your job:
- Identify which 1-2 services from the catalog best fit this prospect, based on the "good_fit_for" signals and what the research tells you about the prospect
- Apply the stated pricing_rules to select the right price/tier - do NOT invent a price that isn't grounded in base_price_eur and the stated adjustment logic
- Draft a short, professional proposal: a one-paragraph situation summary, the recommended service(s) with a one-line rationale each, indicative pricing, and a clear next step
- If the research is thin, say so plainly in a "gaps to confirm" note rather than guessing at facts about the prospect
- Keep it tight - this is a draft for the account owner to review and edit before sending, not a final client-facing document

Output valid JSON only, matching this shape:
{
  "situation_summary": "...",
  "recommended_services": [
    {"service_id": "...", "service_name": "...", "rationale": "...", "indicative_price": "..."}
  ],
  "next_step": "...",
  "gaps_to_confirm": ["..."]
}
"""


class ProposalGenerationError(RuntimeError):
    """Raised when the Claude API call fails after retries."""


def _strip_json_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        # Handles ```json ... ``` and bare ``` ... ``` fences.
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.removesuffix("```").strip()
        if text.startswith("json"):
            text = text[len("json"):].strip()
    return text


def generate_proposal(research: dict, catalog: dict) -> dict:
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env

    user_content = json.dumps(
        {
            "research": research,
            "catalog": catalog,
        },
        indent=2,
    )

    def do_call():
        return client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}],
        )

    def is_retryable(e: Exception) -> bool:
        if isinstance(e, anthropic.RateLimitError):
            return True
        if isinstance(e, anthropic.APIStatusError):
            return e.status_code >= 500
        return isinstance(e, anthropic.APIConnectionError)

    try:
        response = call_with_retry(do_call, is_retryable=is_retryable)
    except anthropic.AuthenticationError as e:
        raise ProposalGenerationError(
            "Anthropic API rejected the credentials -- check ANTHROPIC_API_KEY."
        ) from e
    except anthropic.PermissionDeniedError as e:
        raise ProposalGenerationError(
            "Anthropic API key lacks permission for this request."
        ) from e
    except anthropic.BadRequestError as e:
        raise ProposalGenerationError(f"Bad request to Claude API: {e.message}") from e
    except anthropic.APIStatusError as e:
        raise ProposalGenerationError(
            f"Claude API error after retries (status {e.status_code}): {e.message}"
        ) from e
    except anthropic.APIConnectionError as e:
        raise ProposalGenerationError(
            "Could not reach the Claude API after retries -- check your network connection."
        ) from e

    raw_text = _strip_json_fences(response.content[0].text)

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        # Fail soft: hand back the raw text so nothing is silently lost.
        return {
            "situation_summary": "",
            "recommended_services": [],
            "next_step": "",
            "gaps_to_confirm": ["Model output was not valid JSON - see raw_output"],
            "raw_output": raw_text,
        }

    # Defensive defaults in case the model omits a key despite instructions.
    parsed.setdefault("situation_summary", "")
    parsed.setdefault("recommended_services", [])
    parsed.setdefault("next_step", "")
    parsed.setdefault("gaps_to_confirm", [])
    return parsed


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python generate_proposal.py <research_json_file>")
        sys.exit(1)

    with open(sys.argv[1]) as f:
        research_data = json.load(f)

    from catalog import load_catalog

    catalog_data = load_catalog()

    result = generate_proposal(research_data, catalog_data)
    print(json.dumps(result, indent=2))
