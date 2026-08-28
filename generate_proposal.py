"""
Step 2: Turn (research + service catalog) into a draft proposal.

Requires: pip install anthropic
Requires: ANTHROPIC_API_KEY set in your environment.

MVP scope: rules-based pricing lives in service_catalog.json — the model's
job is to (a) match the prospect to the right service(s), (b) apply your
stated pricing_rules, and (c) write the prose. It is explicitly told not
to invent prices outside your catalog.
"""

import json
import os

import anthropic

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are a proposal-drafting assistant for a B2B services company.

You will be given:
1. Research notes on a prospect company
2. The company's service catalog and pricing rules (JSON)

Your job:
- Identify which 1-2 services from the catalog best fit this prospect, based on the "good_fit_for" signals and what the research tells you about the prospect
- Apply the stated pricing_rules to select the right price/tier — do NOT invent a price that isn't grounded in base_price_eur and the stated adjustment logic
- Draft a short, professional proposal: a one-paragraph situation summary, the recommended service(s) with a one-line rationale each, indicative pricing, and a clear next step
- If the research is thin, say so plainly in a "gaps to confirm" note rather than guessing at facts about the prospect
- Keep it tight — this is a draft for the account owner to review and edit before sending, not a final client-facing document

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


def generate_proposal(research: dict, catalog: dict) -> dict:
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env

    user_content = json.dumps(
        {
            "research": research,
            "catalog": catalog,
        },
        indent=2,
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )

    raw_text = response.content[0].text.strip()
    # Strip accidental markdown fences before parsing
    raw_text = raw_text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        # Fail soft: hand back the raw text so nothing is silently lost
        return {
            "situation_summary": "",
            "recommended_services": [],
            "next_step": "",
            "gaps_to_confirm": ["Model output was not valid JSON — see raw_output"],
            "raw_output": raw_text,
        }


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python generate_proposal.py <research_json_file>")
        sys.exit(1)

    with open(sys.argv[1]) as f:
        research_data = json.load(f)

    with open("service_catalog.json") as f:
        catalog_data = json.load(f)

    result = generate_proposal(research_data, catalog_data)
    print(json.dumps(result, indent=2))
