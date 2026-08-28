"""Pydantic request/response models for the JSON API layer."""

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.pricing_engine import (
    COMPANY_SIZE_BANDS,
    COMPLEXITY_LEVELS,
    CURRENCIES,
    ENGAGEMENT_TYPES,
    SENIORITY_LEVELS,
    URGENCY_LEVELS,
)


class EstimateRequest(BaseModel):
    service_id: int
    company_size_band: str
    client_country: str = Field(min_length=1, max_length=100)
    complexity: str = "medium"
    seniority: str = "mid"
    engagement_type: str = "one_off"
    urgency: str = "standard"
    current_price: float | None = Field(default=None, ge=0)
    currency: str = "EUR"

    @field_validator("company_size_band")
    @classmethod
    def _valid_size(cls, v: str) -> str:
        if v not in COMPANY_SIZE_BANDS:
            raise ValueError(f"company_size_band must be one of {list(COMPANY_SIZE_BANDS)}")
        return v

    @field_validator("complexity")
    @classmethod
    def _valid_complexity(cls, v: str) -> str:
        if v not in COMPLEXITY_LEVELS:
            raise ValueError(f"complexity must be one of {list(COMPLEXITY_LEVELS)}")
        return v

    @field_validator("seniority")
    @classmethod
    def _valid_seniority(cls, v: str) -> str:
        if v not in SENIORITY_LEVELS:
            raise ValueError(f"seniority must be one of {list(SENIORITY_LEVELS)}")
        return v

    @field_validator("engagement_type")
    @classmethod
    def _valid_engagement(cls, v: str) -> str:
        if v not in ENGAGEMENT_TYPES:
            raise ValueError(f"engagement_type must be one of {list(ENGAGEMENT_TYPES)}")
        return v

    @field_validator("urgency")
    @classmethod
    def _valid_urgency(cls, v: str) -> str:
        if v not in URGENCY_LEVELS:
            raise ValueError(f"urgency must be one of {list(URGENCY_LEVELS)}")
        return v

    @field_validator("currency")
    @classmethod
    def _valid_currency(cls, v: str) -> str:
        if v not in CURRENCIES:
            raise ValueError(f"currency must be one of {list(CURRENCIES)}")
        return v


class DriverOut(BaseModel):
    dimension: str
    key: str
    label: str
    multiplier: float
    pct_change: float


class EstimateResponse(BaseModel):
    id: int
    service_id: int
    service_name: str
    price_low: float
    price_typical: float
    price_high: float
    currency: str
    unit_label: str
    confidence: str
    positioning: str | None
    positioning_detail: str | None
    drivers: list[DriverOut]
    calculation_version: str


class LeadRequest(BaseModel):
    email: EmailStr
    estimate_id: int | None = None
    request_type: str = "deeper_benchmark"
