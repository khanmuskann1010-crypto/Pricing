"""JSON API layer for computing estimates (Section 18: API layer between frontend and pricing engine)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.estimate_service import compute_and_log_estimate
from app.models import Service
from app.pricing_engine import EstimateInputs
from app.schemas import DriverOut, EstimateRequest, EstimateResponse

router = APIRouter(prefix="/api", tags=["estimate"])


@router.post("/estimate", response_model=EstimateResponse)
def create_estimate(payload: EstimateRequest, db: Session = Depends(get_db)) -> EstimateResponse:
    service = db.get(Service, payload.service_id)
    if service is None or not service.active:
        raise HTTPException(status_code=404, detail="Unknown or inactive service_id")

    inputs = EstimateInputs(
        service_id=service.id,
        company_size_band=payload.company_size_band,
        client_country=payload.client_country,
        complexity=payload.complexity,
        seniority=payload.seniority if service.supports_seniority else "",
        engagement_type=payload.engagement_type,
        urgency=payload.urgency,
        current_price=payload.current_price,
        currency=payload.currency,
    )

    row, result = compute_and_log_estimate(db, service, inputs)

    return EstimateResponse(
        id=row.id,
        service_id=service.id,
        service_name=service.name,
        price_low=result.price_low,
        price_typical=result.price_typical,
        price_high=result.price_high,
        currency=result.currency,
        unit_label=service.unit_label,
        confidence=result.confidence,
        positioning=result.positioning,
        positioning_detail=result.positioning_detail,
        drivers=[DriverOut(dimension=d.dimension, key=d.key, label=d.label, multiplier=d.multiplier, pct_change=d.pct_change) for d in result.drivers],
        calculation_version=result.calculation_version,
    )
