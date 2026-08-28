"""Lead capture (Section 14): the free benchmark's CTA into a commercial next step."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.email_utils import send_lead_notification
from app.models import Lead, PricingEstimate, Service
from app.schemas import LeadRequest

router = APIRouter(prefix="/api", tags=["leads"])


@router.post("/leads", status_code=201)
def create_lead(payload: LeadRequest, db: Session = Depends(get_db)) -> dict:
    lead = Lead(email=payload.email, estimate_id=payload.estimate_id, request_type=payload.request_type)
    db.add(lead)
    db.commit()  # the lead is saved regardless of whether notification below succeeds

    service_name = "Unspecified service"
    if payload.estimate_id is not None:
        estimate = db.get(PricingEstimate, payload.estimate_id)
        if estimate is not None:
            service = db.get(Service, estimate.service_id)
            if service is not None:
                service_name = service.name

    send_lead_notification(payload.email, service_name, payload.estimate_id)

    return {"status": "ok"}
