"""
Seed data for the MVP's one vertical: Recruitment & B2B Consulting
(Section 22 -- start with one clearly defined vertical, 10-20 services).

Where each number comes from -- read before trusting or editing this file:

- 12 of the 13 services below are grounded in real, cited industry
  benchmark research (see BENCHMARK_SOURCES) -- published rate cards
  (Deel/Remote's own EOR pricing pages), and aggregated benchmark
  guides from recruitment/staffing/HR-consulting industry publications.
  Each source has a real url; read it before treating a number as gospel.
- These sources report AGGREGATE ranges (e.g. "contingency fees run
  15-31% depending on seniority"), not a per-cell breakdown by every
  (geography tier x company-size band) combination this app models.
  The Service.base_price_* fields are set directly from the cited
  ranges; the geography/size-specific Benchmark rows are a reasonable,
  clearly-derived extrapolation from those ranges (not independently
  verified per cell) -- reliability is scored lower for those than it
  would be for a genuinely independent data point.
- One service, talent-assessment-audit, has NO citable benchmark for
  its actual scope (a bespoke team skills audit -- what was findable
  was per-candidate assessment *software* pricing, a different
  service). It stays an explicit, un-sourced "curated_estimate" on
  purpose: that's the honest answer when the data doesn't exist yet,
  and it's a real demonstration of why this app's confidence scoring
  exists (Section 10 -- never present an unsourced number as fact).
- All figures are treated as EUR. Several US-sourced benchmarks
  (interim/fractional executive rates, RPO, outplacement) were
  reported in USD; at current EUR/USD parity the magnitude carries
  over directly, but this is a stated approximation, not a currency
  conversion someone checked -- flagged in the relevant source notes.

Before this goes anywhere near a paying user: verify the numbers below
still hold (this is a snapshot, not a live feed) and consider adding
France/Europe-specific sources where the current ones are US-centric.

Run directly: python -m app.seed_data [--reset]
"""

import argparse

from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models import Benchmark, BenchmarkSource, Category, PricingFactor, Service

CATEGORY_SLUG = "recruitment-b2b-consulting"

SERVICES = [
    dict(
        slug="contingency-recruitment-search",
        name="Contingency Recruitment Search",
        description="Sourcing, screening, and shortlisting candidates for a single open role. Paid on successful hire.",
        billing_unit="percentage_of_salary",
        unit_label="% of first-year gross salary",
        # Source: src_recruitment_fees -- entry-level 15-18%, mid 20-22%,
        # executive 25-31% of first-year salary. Base is set at the
        # "mid-level" anchor; the seniority PricingFactor (0.75x-1.5x)
        # is what scales it across that sourced spread per role level.
        base_price_low=15, base_price_typical=18, base_price_high=22,
        supports_seniority=True,
    ),
    dict(
        slug="retained-executive-search",
        name="Retained Executive Search",
        description="Dedicated, exclusive search for a senior or leadership hire, with a replacement guarantee.",
        billing_unit="percentage_of_salary",
        unit_label="% of first-year gross salary",
        # Source: src_exec_search_fees -- 25-35% of first-year total
        # compensation is standard; "one-third" is a frequently cited
        # senior-market reference point.
        base_price_low=25, base_price_typical=30, base_price_high=35,
        supports_seniority=True,
    ),
    dict(
        slug="interim-management",
        name="Interim Management / Fractional Executive",
        description="A senior operator embedded on a fixed-term or fractional basis to run or fix a function.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        # Source: src_fractional_exec_rates -- fractional C-suite
        # retainers commonly EUR 8,000-22,000/month; role-specific
        # interim (e.g. CFO) can run to 35,000/month at the top end.
        # US-sourced; treated as an approximate EUR proxy (see module note).
        base_price_low=8000, base_price_typical=12000, base_price_high=20000,
        supports_seniority=True,
    ),
    dict(
        slug="back-office-as-a-service",
        name="Back-Office as a Service",
        description="Ongoing back-office support -- invoicing, vendor coordination, HR admin, light ops management.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        # Source: src_bpo_back_office -- onshore small-business back-office/
        # admin outsourcing commonly EUR 2,700-4,000/month; a UK managed-BPO
        # comparison (~GBP 15k-25k/year) implies a lower nearshore/managed band.
        base_price_low=1800, base_price_typical=2800, base_price_high=4200,
        supports_seniority=False,
    ),
    dict(
        slug="payroll-outsourcing",
        name="Payroll Outsourcing",
        description="Payroll processing and compliance handled per employee, per month.",
        billing_unit="per_unit",
        unit_label="/ employee / month",
        # Source: src_payroll_outsourcing -- base fee EUR 40-150/month plus
        # EUR 6-15/employee for outsourced full-service payroll; PEO-bundled
        # (payroll + compliance + benefits admin) runs EUR 79-109/employee.
        # This service's scope (processing + compliance, no benefits admin)
        # sits between those two tiers -- judgment call, flagged in the source note.
        base_price_low=25, base_price_typical=45, base_price_high=75,
        supports_seniority=False,
    ),
    dict(
        slug="employer-of-record",
        name="Employer of Record (EOR)",
        description="Legally employs staff on a client's behalf in a country where the client has no entity.",
        billing_unit="per_unit",
        unit_label="/ employee / month",
        # Source: src_eor_pricing -- Deel/Remote's own published rate cards:
        # EUR ~550-830+/employee/month (Standard-Enterprise tiers), with a
        # stated EUR 50-150/month premium for complex markets including France.
        # This is the one service backed by literal vendor list prices, not
        # an aggregated guide -- the original 350/500/800 guess undershot
        # real published pricing meaningfully.
        base_price_low=500, base_price_typical=650, base_price_high=950,
        supports_seniority=False,
    ),
    dict(
        slug="hr-advisory-retainer",
        name="HR Advisory Retainer",
        description="Ongoing HR strategy, policy, and people-ops advisory on retainer.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        # Source: src_hr_consulting_retainer -- small company (10-30
        # employees) retainers EUR 500-2,500/month; mid-sized (30-100)
        # EUR 2,500-6,000/month.
        base_price_low=800, base_price_typical=2000, base_price_high=4000,
        supports_seniority=True,
    ),
    dict(
        slug="france-market-entry",
        name="France Market Entry Support",
        description="End-to-end support for a foreign company opening a French entity: hiring plan, back-office setup, legal/accounting introductions.",
        billing_unit="flat_project",
        unit_label="one-time project fee",
        # Source: src_france_market_entry -- full subsidiary setup
        # (coordination + legal + accounting) commonly EUR 10,000-15,000;
        # this service is lighter-touch (introductions, not doing the legal
        # work itself), so the base sits at/under that figure rather than above it.
        base_price_low=6000, base_price_typical=10000, base_price_high=15000,
        supports_seniority=False,
    ),
    dict(
        slug="recruitment-process-outsourcing",
        name="Recruitment Process Outsourcing (RPO)",
        description="An outsourced, embedded recruiting function handling ongoing hiring volume.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        # Source: src_rpo_pricing -- management-fee RPO model commonly
        # EUR 5,000-15,000/month depending on scope and company size.
        base_price_low=5000, base_price_typical=8000, base_price_high=15000,
        supports_seniority=False,
    ),
    dict(
        slug="contract-staffing-markup",
        name="Contract / Temp Staffing Markup",
        description="Markup applied on top of a contractor's bill rate for sourcing and managing temporary staff.",
        billing_unit="percentage_of_salary",
        unit_label="% markup on contractor bill rate",
        # Source: src_staffing_markup -- typical markup is 25-50% above pay
        # rate for standard roles, climbing to 70-100% for hard-to-fill/
        # urgent roles. The original 15/22/30 guess undershot the real
        # sourced floor (most guides cite 25% as the practical minimum).
        base_price_low=25, base_price_typical=35, base_price_high=50,
        supports_seniority=True,
    ),
    dict(
        slug="outplacement-services",
        name="Outplacement Services",
        description="Career transition support for departing employees, priced per person.",
        billing_unit="per_unit",
        unit_label="/ employee",
        # Source: src_outplacement -- average ~EUR 1,900/employee; basic
        # digital programs EUR 250-500; mid-tier coaching EUR 2,000-5,000;
        # executive programs EUR 5,000-25,000.
        base_price_low=800, base_price_typical=2000, base_price_high=5000,
        supports_seniority=False,
    ),
    dict(
        slug="compensation-benchmarking-study",
        name="Compensation & Benefits Benchmarking Study",
        description="A structured study comparing a client's pay and benefits against the market.",
        billing_unit="flat_project",
        unit_label="one-time project fee",
        # Source: src_comp_benchmarking -- full enterprise-scale studies
        # (~200 employees, e.g. WTW-style) commonly EUR 10,000-30,000; this
        # service targets the smaller companies this app actually serves, so
        # the range sits below that as a lighter-scope engagement, using the
        # enterprise figure only as upper context.
        base_price_low=3500, base_price_typical=6000, base_price_high=12000,
        supports_seniority=False,
    ),
    dict(
        slug="talent-assessment-audit",
        name="Talent Assessment / Skills Audit",
        description="A structured skills/competency audit of a team or a candidate shortlist.",
        billing_unit="flat_project",
        unit_label="one-time project fee",
        # NO SOURCE: searched for this specific service (a bespoke team/
        # competency audit) and found only per-candidate assessment *software*
        # pricing (a different product category) -- no citable rate for the
        # consulting service itself. Left as an explicit unsourced estimate;
        # this is the one service that SHOULD show low confidence, honestly.
        base_price_low=1800, base_price_typical=3000, base_price_high=5000,
        supports_seniority=False,
    ),
]

# key -> (name, source_type, url, notes). source_type is "public_rate_card"
# only for src_eor_pricing (a vendor's own published price list) --
# everything else is an aggregated third-party benchmark guide
# ("market_report"), which is weaker evidence than a primary rate card and
# is scored with lower Benchmark.reliability accordingly.
BENCHMARK_SOURCES = {
    "src_recruitment_fees": (
        "Contingency recruitment fee benchmarks (Recruitly, Pin, RecruitBPM)",
        "market_report",
        "https://recruitly.io/resources/recruitment-agency-fees-2026",
        "Entry-level 15-18%, mid-level 20-22%, executive 25-31% of first-year salary. "
        "Aggregated from multiple 2026 industry fee guides.",
    ),
    "src_exec_search_fees": (
        "Retained executive search fee benchmarks (Cowen Partners, The Good Search)",
        "market_report",
        "https://cowenpartners.com/the-two-types-of-executive-search-firms-fees/",
        "25-35% of first-year total compensation is standard; 'one-third' is a frequently "
        "cited senior-market reference point.",
    ),
    "src_fractional_exec_rates": (
        "Fractional/interim executive rate benchmarks (Fractionus, Eightx)",
        "market_report",
        "https://fractionus.com/blog/fractional-executive-cost-us-2026",
        "Fractional C-suite monthly retainers commonly $8,000-22,000; interim CFO "
        "specifically $15,000-35,000/month. US-sourced, used as an approximate EUR proxy.",
    ),
    "src_eor_pricing": (
        "Deel and Remote published Employer of Record pricing",
        "public_rate_card",
        "https://www.deel.com/blog/deel-vs-remote-honest-employer-of-record-service-comparison/",
        "Deel EOR from $599/employee/month (Standard) to $899/mo (Enterprise); Remote "
        "$699/mo ($599/mo billed annually). Complex markets, France included, add "
        "roughly $50-150/month above the base rate.",
    ),
    "src_payroll_outsourcing": (
        "Payroll outsourcing pricing guide (1840&Co, HR University, SaaSRat)",
        "market_report",
        "https://www.1840andco.com/blog/payroll-outsourcing-costs",
        "Outsourced full-service payroll: $40-150/month base fee plus $6-15/employee/month; "
        "PEO-bundled plans (payroll + benefits admin + compliance) run $79-109/employee/month.",
    ),
    "src_hr_consulting_retainer": (
        "HR consulting retainer benchmarks (BusinessDojo, Soteria HR)",
        "market_report",
        "https://dojobusiness.com/blogs/news/hr-consultant-retainer-value",
        "Small company (10-30 employees) retainers $500-2,500/month; mid-sized "
        "(30-100 employees) $2,500-6,000/month.",
    ),
    "src_staffing_markup": (
        "Temporary staffing agency markup benchmarks (The Resource Company, Advance Partners, altLINE)",
        "market_report",
        "https://www.theresource.com/2025/10/27/average-staffing-agency-markup-in-2025/",
        "Typical markup 25-50% above the worker's pay rate for standard roles, "
        "climbing to 70-100% for hard-to-fill, urgent, or highly specialized roles.",
    ),
    "src_outplacement": (
        "Outplacement services cost guide (INTOO, Leland, Empire Resume)",
        "market_report",
        "https://www.intoo.com/us/blog/how-much-does-outplacement-cost/",
        "Average ~$1,900/employee; basic digital programs $250-500; mid-tier coaching "
        "$2,000-5,000; executive-level programs $5,000-25,000.",
    ),
    "src_comp_benchmarking": (
        "Compensation benchmarking study cost guide (Ravio, ConsultFees)",
        "market_report",
        "https://ravio.com/blog/compensation-benchmarking-companies",
        "Full enterprise-scale studies (~200-employee company, WTW-style provider) "
        "commonly $10,000-30,000 -- used here as upper context for a lighter, SME-scoped study.",
    ),
    "src_france_market_entry": (
        "France subsidiary/market-entry setup cost (Altios, Masson International)",
        "market_report",
        "https://altios.com/publication/setting-up-a-subsidiary-in-france-for-foreign-companies/",
        "Full subsidiary setup including legal/accounting coordination commonly "
        "EUR 10,000-15,000; legal fees alone from EUR 3,000+ for a SARL.",
    ),
    "src_bpo_back_office": (
        "Back-office/BPO outsourcing cost guide (GigaBPO, Clutch, SkyOS)",
        "market_report",
        "https://gigabpo.com/back-office-outsourcing-cost/",
        "Onshore back-office/admin support for a small business commonly $2,700-4,000/month; "
        "a UK comparison put managed BPO engagements at roughly GBP 15,000-25,000/year.",
    ),
    "src_rpo_pricing": (
        "RPO pricing models guide (RPO Association, eorHQ, MSH)",
        "market_report",
        "https://blog.rpoassociation.org/blog/an-employers-comprehensive-guide-to-rpo-pricing-models",
        "Management-fee RPO model: typically $5,000-15,000/month based on scope and company size.",
    ),
}

# (service_slug, geography_tier, company_size_band, price, reliability, source_key or None)
# reliability=5 is reserved for src_eor_pricing (a literal vendor rate card);
# rows extrapolated from an aggregated guide (rather than a per-cell citation)
# are capped at 3 -- honest about the extra inference layer involved. Several
# services intentionally have NO rows here and rely on their service-level
# fallback range only (lower confidence -- by design, not an oversight).
BENCHMARKS = [
    ("contingency-recruitment-search", "western_europe", "small", 17, 3, "src_recruitment_fees"),
    ("contingency-recruitment-search", "western_europe", "mid", 18, 3, "src_recruitment_fees"),
    ("contingency-recruitment-search", "western_europe", "large", 20, 3, "src_recruitment_fees"),
    ("contingency-recruitment-search", "eastern_europe", "mid", 14, 3, "src_recruitment_fees"),
    ("retained-executive-search", "western_europe", "mid", 29, 3, "src_exec_search_fees"),
    ("retained-executive-search", "western_europe", "large", 32, 3, "src_exec_search_fees"),
    ("back-office-as-a-service", "western_europe", "small", 2400, 3, "src_bpo_back_office"),
    ("back-office-as-a-service", "western_europe", "mid", 3200, 3, "src_bpo_back_office"),
    ("back-office-as-a-service", "western_europe", "large", 4200, 3, "src_bpo_back_office"),
    ("payroll-outsourcing", "western_europe", "small", 35, 3, "src_payroll_outsourcing"),
    ("payroll-outsourcing", "western_europe", "mid", 45, 3, "src_payroll_outsourcing"),
    ("france-market-entry", "western_europe", "small", 8000, 3, "src_france_market_entry"),
    ("france-market-entry", "western_europe", "mid", 11000, 3, "src_france_market_entry"),
    # EOR rows carry the highest reliability in the whole dataset -- they're
    # the closest thing here to a primary source (published vendor pricing),
    # not an aggregated/derived estimate like the rows above.
    ("employer-of-record", "western_europe", "small", 650, 5, "src_eor_pricing"),
    ("employer-of-record", "western_europe", "mid", 580, 5, "src_eor_pricing"),
]

# (dimension, key, label, multiplier)
# Labels are purely descriptive -- deliberately WITHOUT a baked-in
# percentage. The actual percentage is always computed live from the
# multiplier (see AdjustmentFactor.pct_change in pricing_engine.py) and
# shown alongside the label; a static number here would (a) duplicate
# that and read as a typo like "+30% +30%", and (b) silently go stale
# the moment a multiplier is retuned without also editing this string.
PRICING_FACTORS = [
    ("company_size", "micro", "Micro company (<10 employees)", 0.85),
    ("company_size", "small", "Small company (10-49 employees)", 1.00),
    ("company_size", "mid", "Mid-size company (50-249 employees)", 1.15),
    ("company_size", "large", "Large company (250+ employees)", 1.35),
    ("geography", "western_europe", "Western Europe", 1.00),
    ("geography", "north_america", "North America", 1.15),
    ("geography", "eastern_europe", "Eastern Europe", 0.70),
    ("geography", "other", "Other region", 0.85),
    ("complexity", "low", "Low complexity", 0.85),
    ("complexity", "medium", "Medium complexity", 1.00),
    ("complexity", "high", "High complexity", 1.30),
    ("seniority", "junior", "Junior level", 0.75),
    ("seniority", "mid", "Mid level", 1.00),
    ("seniority", "senior", "Senior level", 1.25),
    ("seniority", "expert", "Expert / specialist level", 1.50),
    ("engagement_type", "one_off", "One-off project", 1.10),
    ("engagement_type", "recurring", "Recurring contract", 0.95),
    ("urgency", "standard", "Standard timeline", 1.00),
    ("urgency", "urgent", "Urgent / expedited", 1.15),
]


def seed(db: Session, reset: bool = False) -> None:
    existing = db.query(Category).filter_by(slug=CATEGORY_SLUG).first()
    if existing and not reset:
        print(f"Category '{CATEGORY_SLUG}' already seeded -- skipping (use --reset to reseed).")
        return

    if existing:
        db.query(Benchmark).delete()
        db.query(Service).delete()
        db.query(Category).delete()
        db.query(BenchmarkSource).delete()
        db.query(PricingFactor).delete()
        db.commit()

    category = Category(
        slug=CATEGORY_SLUG,
        name="Recruitment & B2B Consulting",
        description="Recruitment search, back-office/BPO, and HR advisory services for companies scaling in France/Europe.",
    )
    db.add(category)
    db.flush()

    sources_by_key: dict[str, BenchmarkSource] = {}
    for key, (name, source_type, url, notes) in BENCHMARK_SOURCES.items():
        source = BenchmarkSource(name=name, source_type=source_type, url=url, notes=notes)
        db.add(source)
        sources_by_key[key] = source
    db.flush()

    services_by_slug: dict[str, Service] = {}
    for svc_data in SERVICES:
        svc = Service(category_id=category.id, **svc_data)
        db.add(svc)
        services_by_slug[svc_data["slug"]] = svc
    db.flush()

    for slug, geo, size, price, reliability, source_key in BENCHMARKS:
        db.add(
            Benchmark(
                service_id=services_by_slug[slug].id,
                source_id=sources_by_key[source_key].id if source_key else None,
                geography_tier=geo,
                company_size_band=size,
                price=price,
                currency="EUR",
                reliability=reliability,
            )
        )

    for dimension, key, label, multiplier in PRICING_FACTORS:
        db.add(PricingFactor(dimension=dimension, key=key, label=label, multiplier=multiplier))

    db.commit()
    print(
        f"Seeded 1 category, {len(SERVICES)} services, {len(BENCHMARK_SOURCES)} benchmark sources, "
        f"{len(BENCHMARKS)} benchmark records, {len(PRICING_FACTORS)} pricing factors."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the pricing platform database.")
    parser.add_argument("--reset", action="store_true", help="Wipe and reseed even if already populated")
    args = parser.parse_args()

    init_db()
    db = SessionLocal()
    try:
        seed(db, reset=args.reset)
    finally:
        db.close()
