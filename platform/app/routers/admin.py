"""
Admin benchmark management (Section 13). Gated by HTTP Basic auth against
ADMIN_USERNAME/ADMIN_PASSWORD (see config.py) -- deliberately lightweight
(no user accounts/roles) since this is a single-operator MVP tool, but
NOT wide open: if ADMIN_PASSWORD is unset, the whole /admin surface
refuses to serve rather than defaulting to an empty or guessable password.
"""

import secrets

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import ADMIN_PASSWORD, ADMIN_USERNAME
from app.database import get_db
from app.models import Benchmark, BenchmarkSource, PricingEstimate, Service
from app.pricing_engine import COMPANY_SIZE_BANDS, GEOGRAPHY_TIERS
from app.templating import templates

router = APIRouter(prefix="/admin", tags=["admin"])
# auto_error=False: without this, HTTPBasic raises its own 401 the instant a
# request carries no Authorization header at all, before require_admin's body
# ever runs -- which would hide the "admin is disabled" message behind a
# generic auth prompt for the most common case (a plain browser visit).
security = HTTPBasic(auto_error=False)


def require_admin(credentials: HTTPBasicCredentials | None = Depends(security)) -> str:
    if not ADMIN_PASSWORD:
        raise HTTPException(
            status_code=503,
            detail="Admin is disabled: set ADMIN_PASSWORD in .env to enable /admin.",
        )
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Basic"})
    user_ok = secrets.compare_digest(credentials.username, ADMIN_USERNAME)
    pass_ok = secrets.compare_digest(credentials.password, ADMIN_PASSWORD)
    if not (user_ok and pass_ok):
        raise HTTPException(status_code=401, detail="Invalid admin credentials", headers={"WWW-Authenticate": "Basic"})
    return credentials.username


def require_same_origin(request: Request) -> None:
    """
    CSRF defense for the state-changing routes below.

    HTTP Basic Auth credentials are cached by the browser and resent
    automatically on cross-origin requests -- unlike cookies, SameSite
    gives no protection here. Without this check, an admin who has
    logged into /admin and later loads any attacker-influenced page in
    the same browser could have a hidden auto-submitting form silently
    create/edit/delete pricing benchmark data using those cached
    credentials, with no visible sign anything happened.

    Requiring the Origin (falling back to Referer) header to match this
    app's own origin blocks that: a cross-site form POST always carries
    a different origin, while every real submission from the /admin UI
    itself carries this app's own -- and modern browsers send Origin on
    essentially all POST requests, so this doesn't affect normal use.
    """
    expected = f"{request.url.scheme}://{request.url.netloc}"
    source = request.headers.get("origin") or request.headers.get("referer")
    if not source or not source.rstrip("/").startswith(expected):
        raise HTTPException(status_code=403, detail="Cross-origin request rejected (CSRF protection).")


@router.get("/")
def admin_dashboard(
    request: Request,
    service_id: int | None = None,
    geography_tier: str | None = None,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    services = db.query(Service).order_by(Service.name).all()

    query = db.query(Benchmark)
    if service_id:
        query = query.filter(Benchmark.service_id == service_id)
    if geography_tier:
        query = query.filter(Benchmark.geography_tier == geography_tier)
    benchmarks = query.order_by(Benchmark.date_collected.desc()).all()

    total_estimates = db.query(func.count(PricingEstimate.id)).scalar() or 0
    popular = (
        db.query(Service.name, func.count(PricingEstimate.id).label("n"))
        .join(PricingEstimate, PricingEstimate.service_id == Service.id)
        .group_by(Service.id)
        .order_by(func.count(PricingEstimate.id).desc())
        .limit(5)
        .all()
    )
    sources = db.query(BenchmarkSource).all()

    return templates.TemplateResponse(
        request,
        "admin/dashboard.html",
        {
            "services": services,
            "benchmarks": benchmarks,
            "sources": sources,
            "total_estimates": total_estimates,
            "total_benchmarks": len(benchmarks),
            "popular_services": popular,
            "filter_service_id": service_id,
            "filter_geography_tier": geography_tier,
            "company_size_bands": COMPANY_SIZE_BANDS,
            "geography_tiers": GEOGRAPHY_TIERS,
        },
    )


@router.post("/benchmarks")
def create_benchmark(
    service_id: int = Form(...),
    geography_tier: str = Form(...),
    company_size_band: str = Form(...),
    price: float = Form(..., gt=0),
    reliability: int = Form(3, ge=1, le=5),
    source_id: int | None = Form(None),
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
    __: None = Depends(require_same_origin),
):
    db.add(
        Benchmark(
            service_id=service_id,
            geography_tier=geography_tier,
            company_size_band=company_size_band,
            price=price,
            reliability=reliability,
            source_id=source_id,
        )
    )
    db.commit()
    return RedirectResponse(url="/admin/", status_code=303)


@router.post("/benchmarks/{benchmark_id}/update")
def update_benchmark(
    benchmark_id: int,
    price: float = Form(..., gt=0),
    reliability: int = Form(..., ge=1, le=5),
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
    __: None = Depends(require_same_origin),
):
    row = db.get(Benchmark, benchmark_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Benchmark not found")
    row.price = price
    row.reliability = reliability
    db.commit()
    return RedirectResponse(url="/admin/", status_code=303)


@router.post("/benchmarks/{benchmark_id}/delete")
def delete_benchmark(
    benchmark_id: int,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
    __: None = Depends(require_same_origin),
):
    row = db.get(Benchmark, benchmark_id)
    if row is not None:
        db.delete(row)
        db.commit()
    return RedirectResponse(url="/admin/", status_code=303)
