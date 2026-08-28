# Proposal MVP

The smallest end-to-end version of the pricing/proposal tool: give it a
prospect company + a note on what they need, and it drafts a proposal
you can review and send.

> **Two separate tools live in this repo.** This one (repo root) is a
> single-user CLI for drafting a proposal for *one* prospect you already
> have. `platform/` is a different, multi-user web app: a public benchmark
> tool anyone can use to check *any* B2B service price against the market
> ("B2B Pricing Intelligence Platform"). See `platform/README.md` for setup.

## What it does

1. **Research** (`research.py`) — fetches the prospect's public website
   (homepage + About page if found) as context. No LinkedIn/enrichment
   yet — that's v2. Retries transient network errors, rejects unsafe URL
   schemes, and only follows the About link if it stays on the prospect's
   own domain.
2. **Generate** (`generate_proposal.py`) — sends that research plus your
   `service_catalog.json` to Claude (Opus by default — this is a
   client-facing, revenue-relevant document, so reasoning quality on the
   pricing match matters more than speed), which matches the prospect to
   the right service(s) and drafts the proposal. Pricing is grounded in
   *your* catalog, not invented by the model. Retries rate limits and
   server errors automatically; auth/bad-request errors fail fast with a
   clear message instead of retrying forever.
3. **Output** (`main.py`) — writes a branded `.docx` draft to `proposals/`,
   with a real pricing table, your company's one-liner, and a "DRAFT —
   not for external distribution" footer so a half-finished draft is
   never mistaken for something ready to send. Never overwrites a
   previous draft for the same company/day — it appends `_2`, `_3`, etc.

Nothing auto-sends. Every output is a draft for you to edit.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
```

Then open `.env` and set your real `ANTHROPIC_API_KEY` (get one at
https://console.anthropic.com/settings/keys). The tool checks for this key
up front and fails with a clear message if it's missing — it won't burn
time researching a prospect before discovering the run can't finish.

### Trying it without an API key

There's no ongoing free tier for the Claude API — but you don't need one
to try this tool. Pass `--mock` and it skips the Claude call entirely,
using clearly-labeled fake content instead, so you can see the full
research → docx pipeline for $0:

```bash
python main.py --company "Acme Corp" --url "https://acme.com" --mock
```

The output `.docx` has a red "MOCK OUTPUT" banner and every generated
field says `[MOCK]` — it's built to be impossible to mistake for a real
draft or accidentally send to a prospect. Drop `--mock` once you're ready
to generate a real one.

## Before your first *real* run

`service_catalog.json` ships filled in with Rislain's actual service
catalog (recruitment + back-office consulting), so the tool works out of
the box with no setup step. Pricing is grounded in the same sourced
industry benchmarks used in `platform/app/seed_data.py` — see that
file's module docstring for exactly what's cited vs. extrapolated. But
this is still third-party benchmark research, not verified transaction
history:

1. Sanity-check `base_price_eur` / `price_notes` against your own real
   deal history before sending anything to an actual prospect.
2. Add, remove, or reprice services as your actual offering changes.
3. Update `pricing_rules` to match how you actually price.

This file is the whole ballgame — the tool is only as good as what's in
here. Spend real time on it, not the code.

**The tool won't silently run against an unfilled template.** If
`service_catalog.json` still has placeholder text (e.g. `"Your Company
Name"`), or a service that's missing an id/name/pricing model, or a
non-percentage service priced at 0, `main.py` prints exactly what's wrong
and refuses to generate a proposal — pass `--force` if you deliberately
want a draft anyway (useful for testing).

## Run it

```bash
python main.py --company "Acme Corp" --url "https://acme.com" \
    --need "opening a Paris office, hiring 5-10 people this year"
```

Output: `proposals/Acme_Corp_2026-08-28.docx`

Other flags:
- `--catalog <path>` — use a different catalog file (default: `service_catalog.json`)
- `--output-dir <path>` — where drafts are written (default: `proposals/`)
- `--force` — generate even if the catalog has unresolved warnings

## How to validate this is worth building further

Run it against 5 real prospects (past or current) and compare the draft
to what you or Rislain actually sent. The metric that matters at this
stage is **time saved to first draft**, not whether the price is
exactly right — that's what the "gaps to confirm" section is for.

## Running the tests

```bash
pip install -r requirements-dev.txt
pytest
```

The test suite mocks the Anthropic API and network calls (no API key or
internet access required) and covers: catalog validation, URL/scheme
safety and same-domain link following in `research.py`, JSON-fence
stripping and retry/error-classification in `generate_proposal.py`, safe
filename generation, non-clobbering output paths, and a full mocked
end-to-end CLI run that produces a real `.docx`.

## Known MVP limitations (intentional, not bugs)

- Research is website-only — no LinkedIn, Crunchbase, or news lookup
- Pricing logic is whatever you write in plain English in
  `pricing_rules` — the model applies it, it doesn't invent new logic
- No CRM integration, no send step, no multi-user support
- If the model's output isn't valid JSON, the raw text is dumped into
  the doc instead of silently failing — check for a "Raw model output"
  section if something looks off
