"""Shared Jinja2Templates instance -- imported by every router that renders HTML."""

from pathlib import Path

from fastapi.templating import Jinja2Templates

from app.pricing_engine import COMPANY_SIZE_BANDS, GEOGRAPHY_TIERS

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.globals["COMPANY_SIZE_BANDS"] = COMPANY_SIZE_BANDS
templates.env.globals["GEOGRAPHY_TIERS"] = GEOGRAPHY_TIERS
