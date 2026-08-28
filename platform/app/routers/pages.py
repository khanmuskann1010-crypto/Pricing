"""
HTML page routes for the main user flow (Section 4):
landing -> questionnaire -> (submit) -> results.

Uses the Post/Redirect/Get pattern on submit so refreshing the results
page never re-submits the form or double-creates an estimate.
"""

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.estimate_service import compute_and_log_estimate
from app.models import Category, PricingEstimate, Service
from app.pricing_engine import (
    COMPANY_SIZE_BANDS,
    COMPLEXITY_LEVELS,
    CURRENCIES,
    ENGAGEMENT_TYPES,
    SENIORITY_LEVELS,
    URGENCY_LEVELS,
    EstimateInputs,
)
from app.templating import templates

router = APIRouter(tags=["pages"])


@router.get("/")
def landing(request: Request, db: Session = Depends(get_db)):
    service_count = db.query(Service).filter_by(active=True).count()
    return templates.TemplateResponse(request, "landing.html", {"service_count": service_count})


@router.get("/estimate")
def questionnaire(request: Request, db: Session = Depends(get_db)):
    categories = db.query(Category).all()
    services = db.query(Service).filter_by(active=True).order_by(Service.name).all()
    return templates.TemplateResponse(
        request,
        "questionnaire.html",
        {
            "categories": categories,
            "services": services,
            "company_size_bands": COMPANY_SIZE_BANDS,
            "complexity_levels": COMPLEXITY_LEVELS,
            "seniority_levels": SENIORITY_LEVELS,
            "engagement_types": ENGAGEMENT_TYPES,
            "urgency_levels": URGENCY_LEVELS,
            "currencies": CURRENCIES,
        },
    )


@router.post("/estimate/submit")
def submit_estimate(
    service_id: int = Form(...),
    company_size_band: str = Form(...),
    client_country: str = Form(...),
    complexity: str = Form("medium"),
    seniority: str = Form("mid"),
    engagement_type: str = Form("one_off"),
    urgency: str = Form("standard"),
    current_price: str = Form(""),  # optional text input; "" means not provided
    currency: str = Form("EUR"),
    db: Session = Depends(get_db),
):
    service = db.get(Service, service_id)
    if service is None or not service.active:
        raise HTTPException(status_code=404, detail="Unknown or inactive service")

    if currency not in CURRENCIES:
        currency = "EUR"

    parsed_price: float | None = None
    if current_price.strip():
        try:
            parsed_price = float(current_price.replace(",", "").strip())
        except ValueError:
            parsed_price = None  # fail soft: ignore an unparseable current price rather than erroring the whole form

    inputs = EstimateInputs(
        service_id=service.id,
        company_size_band=company_size_band,
        client_country=client_country,
        complexity=complexity,
        seniority=seniority if service.supports_seniority else "",
        engagement_type=engagement_type,
        urgency=urgency,
        current_price=parsed_price,
        currency=currency,
    )

    row, _result = compute_and_log_estimate(db, service, inputs)
    return RedirectResponse(url=f"/results/{row.id}", status_code=303)


@router.get("/results/{estimate_id}")
def results(estimate_id: int, request: Request, db: Session = Depends(get_db)):
    estimate = db.get(PricingEstimate, estimate_id)
    if estimate is None:
        raise HTTPException(status_code=404, detail="Estimate not found")
    service = db.get(Service, estimate.service_id)

    span = max(estimate.price_high - estimate.price_low, 1e-9)
    typical_pct = max(0.0, min(100.0, (estimate.price_typical - estimate.price_low) / span * 100))
    current_price = estimate.inputs_json.get("current_price")
    current_pct = None
    if current_price is not None:
        current_pct = max(0.0, min(100.0, (current_price - estimate.price_low) / span * 100))

    return templates.TemplateResponse(
        request,
        "results.html",
        {
            "estimate": estimate,
            "service": service,
            "typical_pct": typical_pct,
            "current_price": current_price,
            "current_pct": current_pct,
        },
    )
