"""
Bridges the database to the pure pricing_engine: loads the closest-matching
benchmark and the current factor table, calls the engine, and writes the
resulting PricingEstimate audit row. Both the JSON API router and the
HTML form router call compute_and_log_estimate() so there is exactly one
place estimate creation happens.
"""

from dataclasses import asdict

from sqlalchemy.orm import Session

from app.models import Benchmark, PricingEstimate, PricingFactor, Service
from app.pricing_engine import (
    BenchmarkMatch,
    EstimateInputs,
    EstimateResult,
    generate_estimate,
)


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
    benchmark_match = get_benchmark_match(db, service, inputs.company_size_band, inputs.geography_tier())
    factor_table = get_factor_table(db)
    result: EstimateResult = generate_estimate(inputs, benchmark_match, factor_table)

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
        confidence=result.confidence,
        positioning=result.positioning,
        positioning_detail=result.positioning_detail,
        drivers_json=drivers_json,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, result
