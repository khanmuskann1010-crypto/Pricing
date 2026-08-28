from dataclasses import dataclass

import pytest

from app.pricing_engine import (
    CURRENCIES,
    BenchmarkMatch,
    EstimateInputs,
    build_adjustment_factors,
    convert_from_eur,
    convert_to_eur,
    country_to_geography_tier,
    determine_confidence,
    determine_positioning,
    generate_estimate,
    round_to_nice,
)


@dataclass
class Row:
    label: str
    multiplier: float


FACTOR_TABLE = {
    ("company_size", "small"): Row("Small company: baseline", 1.0),
    ("company_size", "mid"): Row("Mid company: +15%", 1.15),
    ("company_size", "large"): Row("Large company: +35%", 1.35),
    ("geography", "western_europe"): Row("Western Europe: baseline", 1.0),
    ("geography", "eastern_europe"): Row("Eastern Europe: -30%", 0.70),
    ("complexity", "low"): Row("Low complexity: -15%", 0.85),
    ("complexity", "medium"): Row("Medium complexity: baseline", 1.0),
    ("complexity", "high"): Row("High complexity: +30%", 1.30),
    ("seniority", "junior"): Row("Junior: -25%", 0.75),
    ("seniority", "mid"): Row("Mid: baseline", 1.0),
    ("seniority", "senior"): Row("Senior: +25%", 1.25),
    ("engagement_type", "one_off"): Row("One-off: +10%", 1.10),
    ("engagement_type", "recurring"): Row("Recurring: -5%", 0.95),
    ("urgency", "standard"): Row("Standard: baseline", 1.0),
    ("urgency", "urgent"): Row("Urgent: +15%", 1.15),
}


@pytest.mark.parametrize(
    "country,expected_tier",
    [
        ("France", "western_europe"),
        ("  germany ", "western_europe"),
        ("United States", "north_america"),
        ("Poland", "eastern_europe"),
        ("Wakanda", "other"),
        ("", "other"),
    ],
)
def test_country_to_geography_tier(country, expected_tier):
    assert country_to_geography_tier(country) == expected_tier


@pytest.mark.parametrize(
    "value,expected",
    [
        (0, 0.0),
        (-5, 0.0),
        (47, 45),  # step 5 below 100
        (523, 525),  # step 25 below 1000
        (5540, 5500),  # step 100 below 10000
        (23260, 23500),  # step 500 at/above 10000
    ],
)
def test_round_to_nice(value, expected):
    assert round_to_nice(value) == expected


def test_build_adjustment_factors_missing_entry_defaults_neutral():
    inputs = EstimateInputs(service_id=1, company_size_band="micro", client_country="France")
    factors = build_adjustment_factors(inputs, {})  # empty table -- nothing should be found
    assert all(f.multiplier == 1.0 for f in factors)


def test_build_adjustment_factors_skips_seniority_when_blank():
    inputs = EstimateInputs(service_id=1, company_size_band="small", client_country="France", seniority="")
    factors = build_adjustment_factors(inputs, FACTOR_TABLE)
    assert not any(f.dimension == "seniority" for f in factors)


@pytest.mark.parametrize(
    "match_quality,sample_size,expected",
    [
        ("exact", 3, "high"),
        ("exact", 5, "high"),
        ("exact", 1, "medium"),
        ("exact", 2, "medium"),
        ("service_fallback", 0, "low"),
    ],
)
def test_determine_confidence(match_quality, sample_size, expected):
    match = BenchmarkMatch(low=1, typical=2, high=3, match_quality=match_quality, sample_size=sample_size)
    assert determine_confidence(match) == expected


def test_determine_positioning_none_when_no_current_price():
    positioning, detail = determine_positioning(None, 100, 150, 200)
    assert positioning is None and detail is None


@pytest.mark.parametrize(
    "current_price,expected_positioning",
    [
        (50, "below_market"),
        (110, "competitive"),
        (150, "average"),
        (190, "premium"),
        (250, "above_market"),
    ],
)
def test_determine_positioning_bands(current_price, expected_positioning):
    positioning, detail = determine_positioning(current_price, 100, 150, 200)
    assert positioning == expected_positioning
    assert detail


def test_generate_estimate_end_to_end():
    inputs = EstimateInputs(
        service_id=1,
        company_size_band="mid",
        client_country="France",
        complexity="medium",
        seniority="senior",
        engagement_type="one_off",
        urgency="standard",
        current_price=3800,
    )
    match = BenchmarkMatch(low=2500, typical=3300, high=4200, match_quality="exact", sample_size=4)
    result = generate_estimate(inputs, match, FACTOR_TABLE)

    assert result.price_low < result.price_typical < result.price_high
    assert result.confidence == "high"
    assert result.positioning == "below_market"
    assert result.drivers[0].dimension == "seniority"  # biggest |pct_change| first
    assert result.calculation_version == "v1.0.0"


def test_generate_estimate_never_inverts_range_with_extreme_factors():
    inputs = EstimateInputs(service_id=1, company_size_band="small", client_country="France")
    # A perfectly flat benchmark (low == typical == high) with a neutral
    # factor table used to round-trip straight through as low == typical
    # == high -- now nudged apart into a real, if narrow, range rather
    # than displaying a degenerate single-point "range".
    match = BenchmarkMatch(low=100, typical=100, high=100, match_quality="exact", sample_size=3)
    result = generate_estimate(inputs, match, {})
    assert result.price_low < result.price_typical < result.price_high


def test_generate_estimate_nudges_apart_a_rounding_collision():
    """
    Regression test: round_to_nice() rounds low/typical/high independently,
    which can coincidentally send two genuinely-different pre-rounded
    values to the identical rounded number (33->35, 38->40, 42->40 here --
    typical and high both land on 40). Caught via a real browser
    screenshot showing 'Typical benchmark: 40' next to a '35-40' range.
    """
    inputs = EstimateInputs(service_id=1, company_size_band="small", client_country="France")
    match = BenchmarkMatch(low=33, typical=38, high=42, match_quality="exact", sample_size=3)
    result = generate_estimate(inputs, match, {})  # empty table -> multiplier 1.0, isolates rounding
    assert result.price_low < result.price_typical < result.price_high


def test_currencies_table_has_eur_at_parity():
    assert CURRENCIES["EUR"]["rate_per_eur"] == 1.0


@pytest.mark.parametrize("currency", ["USD", "GBP", "CHF"])
def test_convert_from_eur_and_back_roundtrips(currency):
    original = 1000.0
    converted = convert_from_eur(original, currency)
    assert converted != original  # actually did something
    back = convert_to_eur(converted, currency)
    assert back == pytest.approx(original, rel=1e-9)


def test_convert_from_eur_unknown_currency_falls_back_to_eur_rate():
    # Defensive default: an unrecognized code should not crash or silently
    # produce a wildly wrong number -- it's treated as 1:1 with EUR.
    assert convert_from_eur(100, "XYZ") == 100
