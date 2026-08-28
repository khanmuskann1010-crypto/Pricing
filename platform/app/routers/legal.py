"""Privacy Policy and Terms of Service pages."""

from fastapi import APIRouter, Request

from app.templating import templates

router = APIRouter(tags=["legal"])

LAST_UPDATED = "2026-08-28"


@router.get("/privacy")
def privacy(request: Request):
    return templates.TemplateResponse(request, "privacy.html", {"last_updated": LAST_UPDATED})


@router.get("/terms")
def terms(request: Request):
    return templates.TemplateResponse(request, "terms.html", {"last_updated": LAST_UPDATED})
