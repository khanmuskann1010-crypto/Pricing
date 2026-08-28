# B2B Pricing Intelligence Platform

A web app that estimates what a B2B service should cost in the market:
answer a short questionnaire, get a credible, explainable price range in
about a minute. This is the MVP scoped in the PRD (landing page ->
questionnaire -> results, plus a lightweight admin for the benchmark
dataset), built for one vertical: **Recruitment & B2B Consulting**.

## Why this exists / how it's different from `../` (the proposal tool)

The rest of this repo (`research.py`, `generate_proposal.py`, `main.py`)
is a single-user CLI that drafts a *specific* proposal for *one* prospect
you already have. This is a different, multi-user product: a public-facing
benchmark tool anyone can use to check *any* price against the market. It
lives in its own `platform/` subdirectory with its own dependencies,
database, and test suite so the two don't get tangled together.

## Architecture (Section 18: keep pricing logic separate, testable, DB-backed)

```
platform/
├── app/
│   ├── pricing_engine.py   # pure calculation logic -- no FastAPI/DB/Jinja imports.
│   │                       # Rules-based, not an LLM call: base benchmark x adjustment
│   │                       # factors (company size, geography, complexity, seniority,
│   │                       # engagement type, urgency) = low/typical/high range.
│   ├── estimate_service.py # bridges the DB to the pure engine; the ONE place
│   │                       # an estimate gets computed and logged (both the JSON
│   │                       # API and the HTML form route call this).
│   ├── models.py           # SQLAlchemy: categories, services, benchmarks,
│   │                       # benchmark_sources, pricing_factors, pricing_estimates
│   │                       # (audit log of every estimate + its inputs + calc
│   │                       # version), leads.
│   ├── seed_data.py        # the one seeded vertical -- see "Data quality" below.
│   ├── routers/
│   │   ├── pages.py        # landing / questionnaire / results (server-rendered HTML)
│   │   ├── estimate.py     # POST /api/estimate (JSON API layer)
│   │   ├── leads.py        # POST /api/leads
│   │   └── admin.py        # /admin -- HTTP Basic-gated benchmark CRUD
│   └── templates/          # Jinja2 + Tailwind (CDN), emerald/gold brand
└── tests/                  # 46 tests, pricing engine unit tests + full API/HTML flow
```

Every estimate the app produces is logged to `pricing_estimates` with the
full input snapshot, the resulting range, and a `calculation_version`
string -- so a past estimate stays explainable even after the underlying
factors or benchmarks are later re-tuned (Section 18).

## Setup

```bash
cd platform
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and set `ADMIN_PASSWORD` if you want to use `/admin` (see
below). No API keys needed -- there's no LLM call anywhere in this MVP,
by design (Section 6: "Do not rely on an LLM alone to invent prices").

## Run it

```bash
uvicorn app.main:app --reload
```

Visit http://127.0.0.1:8000 . The database (SQLite, `pricing_platform.db`)
and the one seeded vertical are created automatically on first startup --
nothing to run manually. Re-seeding is idempotent: it's a no-op once the
vertical already exists, so restarting the server never wipes data you've
added through `/admin`. To force a clean reseed: `python -m app.seed_data --reset`.

## Deploying

No custom domain needed to get this live -- most hosts give you a free
`*.onrender.com` / `*.fly.dev` / `*.up.railway.app` subdomain immediately,
and a custom domain can be pointed at it later with no migration needed.

**Before deploying anywhere, read this:** the app defaults to SQLite, a
single file on the container's own disk. Most free-tier PaaS hosts (Render
included) wipe that disk on every restart or redeploy -- meaning every
benchmark row you add through `/admin` and every lead captured would
silently vanish the next time the app restarts. **Set `DATABASE_URL` to a
real Postgres instance for anything beyond local testing** -- the code
already supports it (`psycopg2-binary` is in `requirements.txt`, and
`postgres://`-style URLs from Render/Heroku are auto-normalized to
`postgresql://` in `app/config.py`). Most hosts offer a free-tier Postgres
instance alongside the free web service.

### Render (recommended -- has a Blueprint already written for this)

`render.yaml` in this directory defines both the web service and a real,
persistent free-tier Postgres database, wired together automatically:

1. Push this repo to GitHub (already done, if you're reading this from
   the repo).
2. render.com -> New -> Blueprint -> connect this repo. Render detects
   `render.yaml` and shows both resources it's about to create.
3. Fill in the env vars it asks for (marked `sync: false` in
   `render.yaml`, so Render prompts for them rather than committing
   them to the repo): `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and
   (optional, for lead email notifications) `SMTP_USERNAME` /
   `SMTP_PASSWORD` -- see "Lead notifications" above.
4. Deploy. You'll get a `https://<name>.onrender.com` URL -- no domain
   purchase needed. Add a custom domain later from the service's
   Settings page whenever you have one; nothing else changes.

### Any other Docker host (Fly.io, Railway, a plain VPS, ...)

The `Dockerfile` is standard and portable -- it's not Render-specific
(only `render.yaml` is). It reads `$PORT` from the environment (falling
back to 8000), which is what most PaaS hosts require. Point
`DATABASE_URL` at a Postgres instance the same way as above; everything
else is the same env vars documented throughout this README.

```bash
docker build -t b2b-pricing-intelligence .
docker run -p 8000:8000 --env-file .env b2b-pricing-intelligence
```

**Note on this Dockerfile:** it follows the standard, widely-used pattern
for a Python/FastAPI service (`python:3.12-slim` base, `pip install -r
requirements.txt`, `uvicorn` as the entrypoint) and the exact same
`requirements.txt` has been installed and exercised throughout this
project's development. The `docker build` itself could not be executed
in this development sandbox -- its network egress policy blocks pulling
base images from Docker Hub's CDN, unrelated to anything in this
Dockerfile -- so build it once yourself before your first real deploy to
confirm it's clean in your environment.

## The admin dashboard

`/admin` lets you add, edit, and delete benchmark records, filter by
service/geography, and see estimate usage. It's gated by HTTP Basic auth
(`ADMIN_USERNAME` / `ADMIN_PASSWORD` in `.env`) -- **if `ADMIN_PASSWORD`
is unset, the entire `/admin` surface refuses to serve (503)** rather than
falling back to an empty or guessable password. This is deliberately
lightweight (no user accounts/roles) since it's a single-operator MVP tool.

The three admin write routes (`POST /admin/benchmarks`, `.../update`,
`.../delete`) also require the request's `Origin` (or `Referer`) header
to match the app's own origin. This matters specifically because HTTP
Basic Auth credentials are cached by the browser and resent automatically
on cross-*origin* requests -- unlike cookies, `SameSite` gives no
protection here -- so without this check, an admin who'd logged into
`/admin` and later loaded any attacker-influenced page in the same
browser could have a hidden auto-submitting form silently write/delete
benchmark data. See `require_same_origin` in `app/routers/admin.py`.

## Lead notifications

The results page's "Get a deeper benchmark" form (`POST /api/leads`)
saves the lead to the database unconditionally, then makes a best-effort
attempt to email `NOTIFY_EMAIL` about it via `app/email_utils.py`. That
email step **fails soft on purpose**: if `SMTP_PASSWORD` isn't set, or
the send fails for any reason (bad credentials, provider outage), the
lead is still saved -- you just don't get notified, and it's logged
rather than raised. See `.env.example` for Gmail App Password setup
(recommended: no new account, just a 2-minute Google Account step) or
point `SMTP_HOST`/`PORT`/`USERNAME`/`PASSWORD` at any other SMTP
provider instead.

## Currency

All benchmark/factor data is stored and computed in EUR internally --
that never changes. The questionnaire's "Display currency" field (EUR,
USD, GBP, CHF) converts the *final* range for display using a snapshot
FX rate table (`CURRENCIES` in `app/pricing_engine.py`, sourced
2026-08-28) and re-rounds it, rather than re-running the whole
calculation in another currency. This is clearly labeled on the results
page ("Converted from EUR at a snapshot exchange rate -- for a ballpark
figure, not for invoicing") -- these rates are not a live feed and will
drift out of date; re-check them if it's been more than a few weeks.

The currency picker is hidden for percentage-of-salary services (e.g.
Contingency Recruitment Search's "18% of first-year salary") since a
percentage isn't a currency amount -- converting it would be
meaningless, so those always compute and display in the unit they're
actually priced in.

If a user enters "your current price" in USD, it's converted back to
EUR before the positioning comparison ("below/within/above market") --
so positioning is correct regardless of which currency was picked, not
just the displayed range.

## Data quality -- read this before showing anyone a real estimate

**12 of the 13 seeded services are grounded in real, cited industry
benchmark research** -- not guesses. `app/seed_data.py` has 12
`BenchmarkSource` rows, each with a real URL, covering published vendor
rate cards (Deel/Remote's own EOR pricing -- the only `public_rate_card`
in the set, and scored with the dataset's highest reliability) and
aggregated benchmark guides from recruitment/staffing/HR-consulting
industry publications (`market_report`). Read the module docstring in
`seed_data.py` for exactly what's sourced vs. extrapolated -- the
short version:

- Service-level `base_price_low/typical/high` ranges come directly from
  the cited sources' aggregate figures.
- The geography/company-size-specific `Benchmark` rows are a reasonable,
  clearly-derived extrapolation from those aggregate ranges (the sources
  don't break pricing down by every geography-tier x size-band
  combination this app models) -- scored at a lower `reliability` than
  a genuinely independent per-cell data point would get.
- **One service, `talent-assessment-audit`, is still an explicit,
  unsourced `curated_estimate`** -- a search for its actual scope (a
  bespoke team skills audit) only turned up per-candidate assessment
  *software* pricing, a different product category, so nothing citable
  exists yet. That's the honest answer per Section 10 (never present an
  unsourced number as fact), and it's a real demonstration of why the
  confidence scoring below exists: run an estimate for that service and
  it should show `Low` confidence, correctly, next to the sourced
  services showing `Medium`/`High`.

This is still a point-in-time research snapshot, not a live feed --
verify a source is still current before relying on it, and prefer
France/Europe-specific sources over the US-centric ones flagged in the
module docstring when you find them.

### How confidence is derived

- **High**: 3+ benchmark records for the exact (service, geography tier,
  company-size band) combination.
- **Medium**: 1-2 exact records. A single record is widened by a fixed
  ±12% band rather than shown as a single point pretending to be a range
  (see `SINGLE_POINT_BAND` in `estimate_service.py`) -- one data point
  isn't a range, and showing it as one would be false precision.
- **Low**: no exact match -- falls back to the service's own
  `base_price_low/typical/high`, a generic starting range for that
  service regardless of geography/size.

## Running the tests

```bash
pip install -r requirements-dev.txt
pytest
```

46 tests: pure pricing-engine unit tests (adjustment math, rounding,
confidence tiers, positioning bands, geography mapping) with no DB/app
needed, plus full API and HTML-flow tests against a disposable temp
SQLite database (the real `pricing_platform.db` is never touched by the
test suite).

## Legal pages (`/privacy`, `/terms`)

Drafted to genuinely reflect what this app actually does (no cookies,
no tracking, the only PII collected is an email address someone
voluntarily submits) rather than generic boilerplate copied from
elsewhere. That said: **this was written by Claude, not reviewed by a
lawyer.** It's a real, honest starting point, not a substitute for
actual legal review -- especially before this handles meaningful EU
traffic under GDPR, get it checked.

## Known MVP limitations (intentional, not bugs -- see PRD Section 21)

- **One vertical, ~13 services.** Per Section 22: "the strongest MVP is
  not the one with the most categories." Adding a category is a
  `seed_data.py` change, not an architecture change.
- **No user accounts.** Estimates aren't tied to a person; `/admin` is a
  single shared password, not per-user roles.
- **No bulk benchmark import.** Records are added one at a time via
  `/admin`. A CSV import is a natural next step once the manual flow is
  validated (Section 13 lists it as a target, not a day-one requirement).
- **No AI Pricing Advisor (V3).** The current price-vs-market comparison
  is rules-based text, not an LLM narrating the result. That's the
  explicit V3 scope in the PRD -- and per Section 18, when it's built it
  should only ever *narrate* what this engine already computed, never
  invent the underlying number.
- **No rate limiting or CAPTCHA** on the public questionnaire or lead
  form -- acceptable for a validation-stage MVP, not for a public launch.

## UI (styling has zero runtime CDN dependency)

CSS is a prebuilt, self-hosted static file (`app/static/tailwind.css`),
not the Tailwind Play CDN script. That wasn't a precaution taken in
advance -- it's a fix for something that actually broke: a real headless-
browser test against the CDN version failed with `ERR_TUNNEL_CONNECTION_
FAILED` under a restricted network, leaving every page completely
unstyled. See `build-assets/README.md` for how to rebuild the CSS after
changing a template's class names -- the running app itself never touches
Node, npm, or any external host to render a page.

## Manual browser verification

`tests/manual_browser_check.py` is a Playwright script (not part of the
pytest suite) that drives the real running server through the full user
flow -- step-by-step form validation, the seniority field toggling,
submit, lead capture, admin auth -- and screenshots every screen. It's
how three real bugs were actually caught (not just inferred from HTTP
status codes): the CDN failure above, a duplicated-percentage display bug
in the drivers list, and a rounding edge case where typical and high
could round to the identical displayed number. Run it against a live
server: `python tests/manual_browser_check.py http://127.0.0.1:8000`.

`tests/mobile_check.py` does the same at a 375px mobile viewport
(`is_mobile=True`) and asserts `document.documentElement.scrollWidth`
never exceeds the viewport on any page -- the PRD (Section 11) requires
mobile-responsive design, and this is what actually checks it rather
than assuming Tailwind's responsive classes are sufficient. It caught
two real horizontal-overflow bugs: a `flex-1` email input that couldn't
shrink below its intrinsic width without `min-w-0`, and (the sneakier
one) a `grid sm:grid-cols-3` stat-card row where `truncate` on one
card's text didn't stop it from setting the grid item's *minimum*
content width, silently forcing the entire page to scroll horizontally
on mobile. Run it the same way: `python tests/mobile_check.py http://127.0.0.1:8000`.
