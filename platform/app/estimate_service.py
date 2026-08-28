"""
Bridges the database to the pure pricing_engine: loads the closest-matching
benchmark and the current factor table, calls the engine, and writes the
resulting PricingEstimate audit row. Both the JSON API router and the
HTML form router call compute_and_log_estimate() so there is exactly one
place estimate creation happens.
"""

from dataclasses import asdict, replace

from sqlalchemy.orm import Session

from app.models import Benchmark, PricingEstimate, PricingFactor, Service
from app.pricing_engine import (
    BenchmarkMatch,
    EstimateInputs,
    EstimateResult,
    convert_from_eur,
    convert_to_eur,
    generate_estimate,
    round_and_dedupe_range,
)

# Percentages (e.g. "18% of first-year salary") aren't a currency amount --
# converting them would be meaningless. Only these billing units represent
# an actual money figure that a display-currency choice should affect.
CONVERTIBLE_BILLING_UNITS = {"flat_project", "monthly_retainer", "per_unit", "hourly"}


class EstimateServiceError(ValueError):
    """Raised for invalid input the pricing engine can't proceed on."""


# A single observed price point isn't a range -- widen it by a fixed band
# so low/typical/high don't collapse to the same number. This is a
# deliberate, documented convention (not a derived statistic): it says
# "here's one data point, plus a plausible margin around it", which is
# more honest than a false-precision single price shown as a "range".
SINGLE_POINT_BAND = 0.12


def get_benchmark_match(db: Session, service: Service, size_band: str, geo_tier: str) -> BenchmarkMatch:
    rows = (
        db.query(Benchmark)
        .filter(
            Benchmark.service_id == service.id,
            Benchmark.geography_tier == geo_tier,
            Benchmark.company_size_band == size_band,
        )
        .all()
    )

    if len(rows) == 1:
        point = rows[0].price
        return BenchmarkMatch(
            low=point * (1 - SINGLE_POINT_BAND),
            typical=point,
            high=point * (1 + SINGLE_POINT_BAND),
            match_quality="exact",
            sample_size=1,
        )

    if rows:
        prices = sorted(r.price for r in rows)
        return BenchmarkMatch(
            low=min(prices),
            typical=prices[len(prices) // 2],
            high=max(prices),
            match_quality="exact",
            sample_size=len(rows),
        )

    return BenchmarkMatch(
        low=service.base_price_low,
        typical=service.base_price_typical,
        high=service.base_price_high,
        match_quality="service_fallback",
        sample_size=0,
    )


def get_factor_table(db: Session) -> dict[tuple[str, str], PricingFactor]:
    return {(f.dimension, f.key): f for f in db.query(PricingFactor).all()}


def compute_and_log_estimate(db: Session, service: Service, inputs: EstimateInputs) -> tuple[PricingEstimate, EstimateResult]:
    # A percentage-based service has no currency to convert -- always
    # compute and display it in the unit it's actually priced in (%).
    display_currency = inputs.currency if service.billing_unit in CONVERTIBLE_BILLING_UNITS else "EUR"

    benchmark_match = get_benchmark_match(db, service, inputs.company_size_band, inputs.geography_tier())
    factor_table = get_factor_table(db)

    # The engine computes and compares everything in EUR internally
    # (benchmarks and factors are EUR-native) -- if the user typed their
    # current price in a different display currency, convert it to EUR
    # *before* the engine sees it, so positioning ("below/above market")
    # is computed correctly regardless of which currency was selected.
    engine_inputs = inputs
    if display_currency != "EUR" and inputs.current_price is not None:
        engine_inputs = replace(inputs, current_price=convert_to_eur(inputs.current_price, display_currency))

    result: EstimateResult = generate_estimate(engine_inputs, benchmark_match, factor_table)

    if display_currency != "EUR":
        # Convert the EUR-computed range for display, then re-round --
        # re-rounding can reintroduce the same collision round_and_dedupe_range
        # already guards against once, so run it again on the converted values.
        price_low, price_typical, price_high = round_and_dedupe_range(
            convert_from_eur(result.price_low, display_currency),
            convert_from_eur(result.price_typical, display_currency),
            convert_from_eur(result.price_high, display_currency),
        )
        result = replace(result, price_low=price_low, price_typical=price_typical, price_high=price_high, currency=display_currency)

    drivers_json = [
        {"dimension": d.dimension, "key": d.key, "label": d.label, "multiplier": d.multiplier, "pct_change": d.pct_change}
        for d in result.drivers
    ]

    row = PricingEstimate(
        service_id=service.id,
        inputs_json={k: v for k, v in asdict(inputs).items()},
        calculation_version=result.calculation_version,
        price_low=result.price_low,
        price_typical=result.price_typical,
        price_high=result.price_high,
        currency=result.currency,
        confidence=result.confidence,
        positioning=result.positioning,
        positioning_detail=result.positioning_detail,
        drivers_json=drivers_json,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, result
