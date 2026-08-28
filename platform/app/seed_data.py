"""
Seed data for the MVP's one vertical: Recruitment & B2B Consulting
(Section 22 -- start with one clearly defined vertical, 10-20 services).

IMPORTANT: these are illustrative starting benchmarks, built from general
market knowledge of French/European recruitment and B2B consulting
pricing structures -- NOT verified, sourced market data. Section 9/10 of
the PRD are explicit that data quality is the product's core advantage
and that unsupported numbers must never be presented as fact. Before
this goes anywhere near a real user, replace/validate every Benchmark
row against real sources and fill in BenchmarkSource.url + notes. That's
why every seeded source is typed "curated_estimate" rather than
"public_rate_card" or "market_report" -- the type itself is an honest
flag that this needs real sourcing.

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
        base_price_low=12, base_price_typical=16, base_price_high=20,
        supports_seniority=True,
    ),
    dict(
        slug="retained-executive-search",
        name="Retained Executive Search",
        description="Dedicated, exclusive search for a senior or leadership hire, with a replacement guarantee.",
        billing_unit="percentage_of_salary",
        unit_label="% of first-year gross salary",
        base_price_low=22, base_price_typical=26, base_price_high=32,
        supports_seniority=True,
    ),
    dict(
        slug="interim-management",
        name="Interim Management / Fractional Executive",
        description="A senior operator embedded on a fixed-term or fractional basis to run or fix a function.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        base_price_low=7000, base_price_typical=10000, base_price_high=15000,
        supports_seniority=True,
    ),
    dict(
        slug="back-office-as-a-service",
        name="Back-Office as a Service",
        description="Ongoing back-office support -- invoicing, vendor coordination, HR admin, light ops management.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        base_price_low=2000, base_price_typical=2800, base_price_high=4500,
        supports_seniority=False,
    ),
    dict(
        slug="payroll-outsourcing",
        name="Payroll Outsourcing",
        description="Payroll processing and compliance handled per employee, per month.",
        billing_unit="per_unit",
        unit_label="/ employee / month",
        base_price_low=35, base_price_typical=55, base_price_high=90,
        supports_seniority=False,
    ),
    dict(
        slug="employer-of-record",
        name="Employer of Record (EOR)",
        description="Legally employs staff on a client's behalf in a country where the client has no entity.",
        billing_unit="per_unit",
        unit_label="/ employee / month",
        base_price_low=350, base_price_typical=500, base_price_high=800,
        supports_seniority=False,
    ),
    dict(
        slug="hr-advisory-retainer",
        name="HR Advisory Retainer",
        description="Ongoing HR strategy, policy, and people-ops advisory on retainer.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        base_price_low=1200, base_price_typical=2000, base_price_high=3500,
        supports_seniority=True,
    ),
    dict(
        slug="france-market-entry",
        name="France Market Entry Support",
        description="End-to-end support for a foreign company opening a French entity: hiring plan, back-office setup, legal/accounting introductions.",
        billing_unit="flat_project",
        unit_label="one-time project fee",
        base_price_low=5000, base_price_typical=8000, base_price_high=13000,
        supports_seniority=False,
    ),
    dict(
        slug="recruitment-process-outsourcing",
        name="Recruitment Process Outsourcing (RPO)",
        description="An outsourced, embedded recruiting function handling ongoing hiring volume.",
        billing_unit="monthly_retainer",
        unit_label="/ month",
        base_price_low=4500, base_price_typical=7000, base_price_high=12000,
        supports_seniority=False,
    ),
    dict(
        slug="contract-staffing-markup",
        name="Contract / Temp Staffing Markup",
        description="Markup applied on top of a contractor's bill rate for sourcing and managing temporary staff.",
        billing_unit="percentage_of_salary",
        unit_label="% markup on contractor bill rate",
        base_price_low=15, base_price_typical=22, base_price_high=30,
        supports_seniority=True,
    ),
    dict(
        slug="outplacement-services",
        name="Outplacement Services",
        description="Career transition support for departing employees, priced per person.",
        billing_unit="per_unit",
        unit_label="/ employee",
        base_price_low=1200, base_price_typical=2200, base_price_high=3800,
        supports_seniority=False,
    ),
    dict(
        slug="compensation-benchmarking-study",
        name="Compensation & Benefits Benchmarking Study",
        description="A structured study comparing a client's pay and benefits against the market.",
        billing_unit="flat_project",
        unit_label="one-time project fee",
        base_price_low=3500, base_price_typical=5500, base_price_high=9000,
        supports_seniority=False,
    ),
    dict(
        slug="talent-assessment-audit",
        name="Talent Assessment / Skills Audit",
        description="A structured skills/competency audit of a team or a candidate shortlist.",
        billing_unit="flat_project",
        unit_label="one-time project fee",
        base_price_low=1800, base_price_typical=3000, base_price_high=5000,
        supports_seniority=False,
    ),
]

# (service_slug, geography_tier, company_size_band, price, reliability)
# A handful of services get real geography/size-specific rows so the
# confidence scoring has something to differentiate; the rest rely on
# their service-level fallback range only (lower confidence -- honest,
# not a bug).
BENCHMARKS = [
    ("contingency-recruitment-search", "western_europe", "small", 15, 4),
    ("contingency-recruitment-search", "western_europe", "mid", 16, 4),
    ("contingency-recruitment-search", "western_europe", "large", 18, 3),
    ("contingency-recruitment-search", "eastern_europe", "mid", 12, 3),
    ("retained-executive-search", "western_europe", "mid", 26, 4),
    ("retained-executive-search", "western_europe", "large", 28, 4),
    ("back-office-as-a-service", "western_europe", "small", 2400, 4),
    ("back-office-as-a-service", "western_europe", "mid", 3200, 4),
    ("back-office-as-a-service", "western_europe", "large", 4200, 3),
    ("payroll-outsourcing", "western_europe", "small", 45, 3),
    ("payroll-outsourcing", "western_europe", "mid", 55, 4),
    ("france-market-entry", "western_europe", "small", 7000, 3),
    ("france-market-entry", "western_europe", "mid", 9000, 3),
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

    source = BenchmarkSource(
        name="Curated starting estimate (needs real-world validation)",
        source_type="curated_estimate",
        url="",
        notes="Seeded from general market knowledge of French/European recruitment and consulting "
        "pricing structures, not from verified rate cards. Replace with sourced data before "
        "using this for real user-facing estimates -- see seed_data.py module docstring.",
    )
    db.add(source)
    db.flush()

    services_by_slug: dict[str, Service] = {}
    for svc_data in SERVICES:
        svc = Service(category_id=category.id, **svc_data)
        db.add(svc)
        services_by_slug[svc_data["slug"]] = svc
    db.flush()

    for slug, geo, size, price, reliability in BENCHMARKS:
        db.add(
            Benchmark(
                service_id=services_by_slug[slug].id,
                source_id=source.id,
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
        f"Seeded 1 category, {len(SERVICES)} services, {len(BENCHMARKS)} benchmark records, "
        f"{len(PRICING_FACTORS)} pricing factors."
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
