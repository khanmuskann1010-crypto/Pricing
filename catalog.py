"""
Load and validate service_catalog.json.

The proposal generator is only as good as this file (see README). This
module catches the most common way the tool goes wrong silently: running
against a catalog that's still full of placeholder text from the template,
producing a proposal that *looks* real but recommends "Service name" at
EUR 0.
"""

import json
from pathlib import Path

PLACEHOLDER_MARKERS = {
    "your company name",
    "one sentence describing what you do and for whom",
    "service name (e.g. recruitment retainer)",
    "second service",
}

REQUIRED_SERVICE_FIELDS = ("id", "name", "pricing_model")
VALID_PRICING_MODELS = {"flat", "tiered", "percentage", "hourly"}


class CatalogError(ValueError):
    """Raised when service_catalog.json is missing, malformed, or unfilled."""


def load_catalog(path: str = "service_catalog.json") -> dict:
    catalog_path = Path(path)
    if not catalog_path.exists():
        raise CatalogError(
            f"'{path}' not found. Restore service_catalog.json from the repo "
            "(git checkout service_catalog.json) or pass --catalog with the "
            "correct path to your services/pricing file."
        )

    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CatalogError(f"'{path}' is not valid JSON: {e}") from e

    return catalog


def validate_catalog(catalog: dict) -> list[str]:
    """
    Returns a list of human-readable problems. An empty list means the
    catalog is well-formed and doesn't look like an unfilled template.
    Does not raise -- callers decide whether warnings are fatal.
    """
    problems: list[str] = []

    company = catalog.get("company_profile", {})
    name = str(company.get("name", "")).strip()
    if not name:
        problems.append("company_profile.name is empty.")
    elif name.strip().lower() in PLACEHOLDER_MARKERS:
        problems.append(
            "company_profile.name still has the placeholder value "
            f"'{name}' -- set your real company name."
        )

    one_liner = str(company.get("one_liner", "")).strip()
    if one_liner.strip().lower() in PLACEHOLDER_MARKERS:
        problems.append("company_profile.one_liner still has placeholder text.")

    services = catalog.get("services", [])
    if not services:
        problems.append("services[] is empty -- add at least one real service.")

    seen_ids = set()
    for i, svc in enumerate(services):
        label = f"services[{i}]"
        missing = [f for f in REQUIRED_SERVICE_FIELDS if not str(svc.get(f, "")).strip()]
        if missing:
            problems.append(f"{label} is missing required field(s): {', '.join(missing)}.")

        svc_name = str(svc.get("name", "")).strip().lower()
        if svc_name in PLACEHOLDER_MARKERS or svc_name == "":
            problems.append(f"{label}.name looks like unfilled placeholder text.")

        svc_id = svc.get("id")
        if svc_id in seen_ids:
            problems.append(f"{label}.id '{svc_id}' is duplicated -- ids must be unique.")
        seen_ids.add(svc_id)

        model = svc.get("pricing_model")
        if model not in VALID_PRICING_MODELS:
            problems.append(
                f"{label}.pricing_model '{model}' is not one of "
                f"{sorted(VALID_PRICING_MODELS)}."
            )

        price = svc.get("base_price_eur")
        if model in ("flat", "tiered", "hourly") and not isinstance(price, (int, float)):
            problems.append(f"{label}.base_price_eur must be a number, got {price!r}.")
        elif isinstance(price, (int, float)) and price < 0:
            problems.append(f"{label}.base_price_eur cannot be negative.")
        elif model in ("flat", "tiered", "hourly") and isinstance(price, (int, float)) and price == 0:
            problems.append(
                f"{label} ('{svc.get('name')}') has base_price_eur = 0 -- "
                "looks unset unless the service is genuinely free."
            )

    return problems
