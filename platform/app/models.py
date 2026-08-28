"""
SQLAlchemy data model.

Deliberately matches the PRD's data model (Section 19) trimmed to what the
MVP actually needs: no user accounts / companies / saved-recommendation
tables yet (V2), but everything the pricing engine and admin screen need
to be real and auditable is here from day one -- especially
PricingEstimate, which logs the inputs and calculation version behind
every number the app has ever shown someone (Section 18: "Log the inputs
and calculation version used for every estimate").
"""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Category(Base):
    """A B2B vertical, e.g. 'Recruitment & B2B Consulting'. MVP ships one."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")

    services: Mapped[list["Service"]] = relationship(back_populates="category")


class Service(Base):
    """
    One priceable service/product within a category, e.g. "Contingency
    Recruitment Search". Carries a service-level fallback price range used
    when no closer-matching Benchmark record exists for the requested
    geography/company-size combination -- this is what keeps an estimate
    possible (with lower confidence) even for a thin dataset.
    """

    __tablename__ = "services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")

    # "flat_project" | "monthly_retainer" | "percentage_of_salary" | "hourly" | "per_unit"
    billing_unit: Mapped[str] = mapped_column(String(32))
    unit_label: Mapped[str] = mapped_column(String(64), default="")  # e.g. "/ month", "% of first-year salary"

    # Service-level fallback range, in EUR (or % points when billing_unit is percentage_of_salary).
    base_price_low: Mapped[float] = mapped_column(Float)
    base_price_typical: Mapped[float] = mapped_column(Float)
    base_price_high: Mapped[float] = mapped_column(Float)

    supports_seniority: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    category: Mapped["Category"] = relationship(back_populates="services")
    benchmarks: Mapped[list["Benchmark"]] = relationship(back_populates="service", cascade="all, delete-orphan")


class BenchmarkSource(Base):
    """Where a benchmark data point came from -- required for Section 10 trust/explainability."""

    __tablename__ = "benchmark_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    # "public_rate_card" | "market_report" | "curated_estimate" | "user_submitted"
    source_type: Mapped[str] = mapped_column(String(32))
    url: Mapped[str] = mapped_column(String(500), default="")
    notes: Mapped[str] = mapped_column(Text, default="")

    benchmarks: Mapped[list["Benchmark"]] = relationship(back_populates="source")


class Benchmark(Base):
    """
    One observed/curated price data point for a service in a specific
    geography tier and company-size band. The pricing engine prefers the
    tightest matching set of these over a service's generic fallback range,
    and confidence scoring is directly a function of how many it finds.
    """

    __tablename__ = "benchmarks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("benchmark_sources.id"), nullable=True)

    geography_tier: Mapped[str] = mapped_column(String(32))  # see pricing_engine.GEOGRAPHY_TIERS
    company_size_band: Mapped[str] = mapped_column(String(32))  # see pricing_engine.COMPANY_SIZE_BANDS

    price: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8), default="EUR")

    # 1 (low confidence) - 5 (high confidence), set by whoever curates the record.
    reliability: Mapped[int] = mapped_column(Integer, default=3)

    date_collected: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)

    service: Mapped["Service"] = relationship(back_populates="benchmarks")
    source: Mapped["BenchmarkSource | None"] = relationship(back_populates="benchmarks")


class PricingFactor(Base):
    """
    An adjustment multiplier, e.g. (dimension='company_size', key='mid',
    multiplier=1.15). Kept in the database (not hardcoded in the engine)
    so factors can be re-tuned without a code change or redeploy.
    """

    __tablename__ = "pricing_factors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dimension: Mapped[str] = mapped_column(String(32), index=True)
    key: Mapped[str] = mapped_column(String(32))
    label: Mapped[str] = mapped_column(String(120))
    multiplier: Mapped[float] = mapped_column(Float)


class PricingEstimate(Base):
    """
    An immutable audit log row written on every estimate the app produces.
    Stores the raw input snapshot and the calculation engine version so a
    past estimate can always be explained or reproduced, even after the
    factors/benchmarks it used have since changed.
    """

    __tablename__ = "pricing_estimates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))

    inputs_json: Mapped[dict] = mapped_column(JSON)
    calculation_version: Mapped[str] = mapped_column(String(16))

    price_low: Mapped[float] = mapped_column(Float)
    price_typical: Mapped[float] = mapped_column(Float)
    price_high: Mapped[float] = mapped_column(Float)
    # ISO code of the currency the prices above are actually denominated
    # in (what the user saw), not necessarily EUR -- the engine computes
    # in EUR internally, but a non-EUR display currency gets converted
    # and re-rounded before being stored, so this column records which.
    currency: Mapped[str] = mapped_column(String(8), default="EUR")
    confidence: Mapped[str] = mapped_column(String(16))  # "low" | "medium" | "high"
    positioning: Mapped[str | None] = mapped_column(String(32), nullable=True)
    positioning_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Full driver breakdown at the time of calculation, so a past estimate
    # stays explainable even after factors/benchmarks are later re-tuned.
    drivers_json: Mapped[list] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class Lead(Base):
    """An email capture from the results page CTA (Section 14)."""

    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320))
    estimate_id: Mapped[int | None] = mapped_column(ForeignKey("pricing_estimates.id"), nullable=True)
    request_type: Mapped[str] = mapped_column(String(32), default="deeper_benchmark")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
