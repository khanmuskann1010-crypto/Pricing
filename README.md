# Proposal MVP

The smallest end-to-end version of the pricing/proposal tool: give it a
prospect company + a note on what they need, and it drafts a proposal
you can review and send.

## What it does

1. **Research** (`research.py`) — fetches the prospect's public website
   (homepage + About page if found) as context. No LinkedIn/enrichment
   yet — that's v2.
2. **Generate** (`generate_proposal.py`) — sends that research plus your
   `service_catalog.json` to Claude, which matches the prospect to the
   right service(s) and drafts the proposal. Pricing is grounded in
   *your* catalog, not invented by the model.
3. **Output** (`main.py`) — writes a `.docx` draft to `proposals/`.

Nothing auto-sends. Every output is a draft for you to edit.

## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key-here"
```

## Before your first real run

Fill in `service_catalog.json` with your actual services, pricing, and
pricing rules. This file is the whole ballgame — the tool is only as
good as what's in here. Spend real time on it, not the code.

## Run it

```bash
python main.py --company "Acme Corp" --url "https://acme.com" \
    --need "opening a Paris office, hiring 5-10 people this year"
```

Output: `proposals/Acme_Corp_2026-08-28.docx`

## How to validate this is worth building further

Run it against 5 real prospects (past or current) and compare the draft
to what you or Rislain actually sent. The metric that matters at this
stage is **time saved to first draft**, not whether the price is
exactly right — that's what the "gaps to confirm" section is for.

## Known MVP limitations (intentional, not bugs)

- Research is website-only — no LinkedIn, Crunchbase, or news lookup
- Pricing logic is whatever you write in plain English in
  `pricing_rules` — the model applies it, it doesn't invent new logic
- No CRM integration, no send step, no multi-user support
- If the model's output isn't valid JSON, the raw text is dumped into
  the doc instead of silently failing — check for a "Raw model output"
  section if something looks off
