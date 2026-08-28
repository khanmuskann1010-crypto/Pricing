"""
The pricing engine: pure calculation logic, deliberately independent of
FastAPI, SQLAlchemy sessions, or Jinja2. Every public function here takes
plain Python values in and returns plain Python values out, so it can be
unit-tested without a running app or a database fixture (Section 18:
"Create clear calculation functions that can be tested independently").

Conceptual model (Section 6):
  base benchmark -> category adjustment -> geography adjustment
  -> company-size adjustment -> complexity adjustment -> seniority
  adjustment -> contract/volume adjustment -> final range

This is intentionally NOT an LLM call. An LLM never invents the underlying
number here -- see V3's AI Pricing Advisor (out of scope for this MVP),
which will only ever *narrate* what this engine already computed.
"""

from dataclasses import dataclass, field
from typing import Protocol

CALCULATION_VERSION = "v1.0.0"


class FactorLike(Protocol):
    """Structural type for a factor-table row -- app.models.PricingFactor
    satisfies this without any import, keeping this module DB-agnostic."""

    label: str
    multiplier: float

# --- Enumerations shared by the questionnaire, the DB, and the engine ---

COMPANY_SIZE_BANDS = {
    "micro": "1-9 employees",
    "small": "10-49 employees",
    "mid": "50-249 employees",
    "large": "250+ employees",
}

GEOGRAPHY_TIERS = {
    "western_europe": "Western Europe",
    "north_america": "North America",
    "eastern_europe": "Eastern Europe",
    "other": "Other / rest of world",
}

COMPLEXITY_LEVELS = {"low": "Low", "medium": "Medium", "high": "High"}
SENIORITY_LEVELS = {"junior": "Junior", "mid": "Mid-level", "senior": "Senior", "expert": "Expert / specialist"}
ENGAGEMENT_TYPES = {"one_off": "One-off project", "recurring": "Recurring contract"}
URGENCY_LEVELS = {"standard": "Standard timeline", "urgent": "Urgent / expedited"}

# Snapshot FX rates (units of currency per 1 EUR), sourced 2026-08-28 --
# NOT a live feed. All benchmark/factor data is EUR-native; these exist
# only to convert the *final* computed range for display in another
# currency (see estimate_service.py) and are precise enough for a
# ballpark estimate, not for anyone's actual invoicing. Re-check before
# relying on them if it's been more than a few weeks.
FX_RATES_AS_OF = "2026-08-28"
CURRENCIES = {
    "EUR": {"label": "Euro (EUR)", "symbol": "€", "rate_per_eur": 1.0},
    "USD": {"label": "US Dollar (USD)", "symbol": "$", "rate_per_eur": 1.1675},
    "GBP": {"label": "British Pound (GBP)", "symbol": "£", "rate_per_eur": 0.8574},
    "CHF": {"label": "Swiss Franc (CHF)", "symbol": "Fr", "rate_per_eur": 0.9367},
}


def convert_from_eur(amount_eur: float, currency: str) -> float:
    rate = CURRENCIES.get(currency, CURRENCIES["EUR"])["rate_per_eur"]
    return amount_eur * rate


def convert_to_eur(amount: float, currency: str) -> float:
    rate = CURRENCIES.get(currency, CURRENCIES["EUR"])["rate_per_eur"]
    return amount / rate

# Best-effort country -> geography tier lookup. Deliberately short and
# explicit rather than exhaustive -- unmapped countries fall back to
# "other" rather than silently guessing. Extend as real users show up.
_COUNTRY_TIER_MAP = {
    **{c: "western_europe" for c in (
        "france", "germany", "united kingdom", "uk", "netherlands", "belgium",
        "switzerland", "austria", "ireland", "spain", "italy", "portugal",
        "sweden", "denmark", "norway", "finland", "luxembourg",
    )},
    **{c: "north_america" for c in ("united states", "usa", "us", "canada")},
    **{c: "eastern_europe" for c in (
        "poland", "romania", "hungary", "czech republic", "czechia",
        "bulgaria", "slovakia", "ukraine", "serbia", "croatia",
    )},
}


def country_to_geography_tier(country: str) -> str:
    return _COUNTRY_TIER_MAP.get(country.strip().lower(), "other")


@dataclass
class EstimateInputs:
    service_id: int
    company_size_band: str  # key from COMPANY_SIZE_BANDS
    client_country: str
    complexity: str = "medium"  # key from COMPLEXITY_LEVELS
    seniority: str = "mid"  # key from SENIORITY_LEVELS
    engagement_type: str = "one_off"  # key from ENGAGEMENT_TYPES
    urgency: str = "standard"  # key from URGENCY_LEVELS
    current_price: float | None = None
    # Display currency requested by the user (key from CURRENCIES). Note:
    # `current_price` above is always in THIS currency, not EUR -- the
    # engine itself still computes and compares everything in EUR
    # internally (see estimate_service.py, which converts current_price
    # to EUR before calling generate_estimate() and converts the output
    # range back to this currency afterward).
    currency: str = "EUR"

    def geography_tier(self) -> str:
        return country_to_geography_tier(self.client_country)


@dataclass
class BenchmarkMatch:
    """What the DB layer hands the engine after looking up Benchmark rows."""

    low: float
    typical: float
    high: float
    match_quality: str  # "exact" (service+size+geo) | "service_fallback"
    sample_size: int  # how many Benchmark rows backed this (0 for pure fallback)


@dataclass
class AdjustmentFactor:
    dimension: str
    key: str
    label: str
    multiplier: float

    @property
    def pct_change(self) -> float:
        return (self.multiplier - 1.0) * 100


@dataclass
class EstimateResult:
    price_low: float
    price_typical: float
    price_high: float
    currency: str
    confidence: str  # "low" | "medium" | "high"
    positioning: str | None
    positioning_detail: str | None
    drivers: list[AdjustmentFactor] = field(default_factory=list)
    calculation_version: str = CALCULATION_VERSION


def build_adjustment_factors(inputs: EstimateInputs, factor_table: dict[tuple[str, str], FactorLike]) -> list[AdjustmentFactor]:
    """
    factor_table maps (dimension, key) -> a row-like object with .label and
    .multiplier (matches app.models.PricingFactor, but any object with
    those two attributes works -- keeps this testable without the ORM).
    Missing entries default to a neutral 1.0x multiplier rather than
    raising, so an incomplete factor table degrades gracefully instead of
    breaking every estimate.
    """
    dims = [
        ("company_size", inputs.company_size_band),
        ("geography", inputs.geography_tier()),
        ("complexity", inputs.complexity),
        ("engagement_type", inputs.engagement_type),
        ("urgency", inputs.urgency),
    ]
    if inputs.seniority:
        dims.append(("seniority", inputs.seniority))

    factors = []
    for dimension, key in dims:
        row = factor_table.get((dimension, key))
        if row is None:
            factors.append(AdjustmentFactor(dimension, key, f"{dimension}={key} (no data, neutral)", 1.0))
        else:
            factors.append(AdjustmentFactor(dimension, key, row.label, row.multiplier))
    return factors


def _combined_multiplier(factors: list[AdjustmentFactor]) -> float:
    total = 1.0
    for f in factors:
        total *= f.multiplier
    return total


def _step_for(value: float) -> int:
    if value < 100:
        return 5
    if value < 1000:
        return 25
    if value < 10000:
        return 100
    return 500


def round_to_nice(value: float) -> float:
    """Round to a step size proportional to magnitude so numbers read as a
    credible range, not false-precision decimals (Section 10)."""
    if value <= 0:
        return 0.0
    step = _step_for(value)
    return round(value / step) * step


def round_and_dedupe_range(low: float, typical: float, high: float) -> tuple[float, float, float]:
    """
    Round a low/typical/high triple to 'nice' numbers and guarantee
    strictly increasing output. Shared by generate_estimate() (EUR) and
    the currency-conversion step in estimate_service.py -- re-rounding
    after converting to a different display currency can reintroduce
    the same rounding-collision risk this already guards against.
    """
    price_low = round_to_nice(low)
    price_typical = round_to_nice(typical)
    price_high = round_to_nice(high)

    # Conversion/adjustment should never invert the range -- guard rather
    # than show a nonsensical low > high.
    if price_low > price_high:
        price_low, price_high = price_high, price_low
    price_typical = min(max(price_typical, price_low), price_high)

    # Rounding each bound independently can coincidentally collapse two of
    # them onto the identical displayed number (e.g. typical == high) even
    # when they were genuinely distinct beforehand -- nudge apart by one
    # rounding step rather than show a fake single-point "range".
    step = _step_for(price_high) or 1
    if price_typical <= price_low:
        price_typical = price_low + step
    if price_high <= price_typical:
        price_high = price_typical + step

    return price_low, price_typical, price_high


def determine_confidence(match: BenchmarkMatch) -> str:
    if match.match_quality == "exact" and match.sample_size >= 3:
        return "high"
    if match.match_quality == "exact" and match.sample_size >= 1:
        return "medium"
    return "low"


def determine_positioning(current_price: float | None, low: float, typical: float, high: float) -> tuple[str | None, str | None]:
    if current_price is None:
        return None, None

    if current_price < low:
        return "below_market", (
            "Your current price is below the estimated market range -- there may be pricing headroom."
        )
    if current_price > high:
        return "above_market", (
            "Your current price is above the estimated market range. That can be justified by strong "
            "differentiation, but it's worth confirming the positioning is intentional."
        )

    span = max(high - low, 1e-9)
    position_in_range = (current_price - low) / span
    if position_in_range < 1 / 3:
        return "competitive", "Your current price sits in the competitive (lower) part of the market range."
    if position_in_range < 2 / 3:
        return "average", "Your current price is broadly aligned with the typical market range."
    return "premium", "Your current price sits in the premium (upper) part of the market range."


def generate_estimate(inputs: EstimateInputs, benchmark_match: BenchmarkMatch, factor_table: dict) -> EstimateResult:
    factors = build_adjustment_factors(inputs, factor_table)
    multiplier = _combined_multiplier(factors)

    price_low, price_typical, price_high = round_and_dedupe_range(
        benchmark_match.low * multiplier,
        benchmark_match.typical * multiplier,
        benchmark_match.high * multiplier,
    )

    confidence = determine_confidence(benchmark_match)
    positioning, positioning_detail = determine_positioning(inputs.current_price, price_low, price_typical, price_high)

    # Biggest drivers first -- the ones actually worth explaining to the user.
    drivers = sorted(factors, key=lambda f: abs(f.pct_change), reverse=True)

    return EstimateResult(
        price_low=price_low,
        price_typical=price_typical,
        price_high=price_high,
        currency="EUR",
        confidence=confidence,
        positioning=positioning,
        positioning_detail=positioning_detail,
        drivers=drivers,
    )
