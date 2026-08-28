"""Lead capture (Section 14): the free benchmark's CTA into a commercial next step."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Lead
from app.schemas import LeadRequest

router = APIRouter(prefix="/api", tags=["leads"])


@router.post("/leads", status_code=201)
def create_lead(payload: LeadRequest, db: Session = Depends(get_db)) -> dict:
    lead = Lead(email=payload.email, estimate_id=payload.estimate_id, request_type=payload.request_type)
    db.add(lead)
    db.commit()
    return {"status": "ok"}
