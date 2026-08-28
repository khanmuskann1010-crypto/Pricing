import json
from pathlib import Path

import pytest

from catalog import CatalogError, load_catalog, validate_catalog

REPO_ROOT = Path(__file__).resolve().parent.parent

BLANK_TEMPLATE = {
    "company_profile": {
        "name": "Your Company Name",
        "one_liner": "One sentence describing what you do and for whom.",
        "differentiators": [],
    },
    "services": [
        {
            "id": "svc_1",
            "name": "Service name (e.g. Recruitment Retainer)",
            "description": "",
            "good_fit_for": [],
            "pricing_model": "flat",
            "base_price_eur": 0,
            "price_notes": "",
        }
    ],
    "pricing_rules": [],
    "proposal_tone": "professional",
}


def test_shipped_catalog_loads_and_validates_clean():
    catalog = load_catalog(str(REPO_ROOT / "service_catalog.json"))
    problems = validate_catalog(catalog)
    assert problems == []


def test_load_catalog_missing_file_raises():
    with pytest.raises(CatalogError, match="not found"):
        load_catalog("does_not_exist.json")


def test_load_catalog_bad_json_raises(tmp_path):
    bad_file = tmp_path / "broken.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(CatalogError, match="not valid JSON"):
        load_catalog(str(bad_file))


def test_validate_catalog_flags_blank_template():
    problems = validate_catalog(BLANK_TEMPLATE)
    assert any("company_profile.name" in p for p in problems)
    assert any("services[0].name" in p for p in problems)
    assert any("base_price_eur = 0" in p for p in problems)


def test_validate_catalog_flags_duplicate_ids():
    catalog = json.loads(json.dumps(BLANK_TEMPLATE))
    catalog["services"].append(dict(catalog["services"][0]))
    problems = validate_catalog(catalog)
    assert any("duplicated" in p for p in problems)


def test_validate_catalog_flags_invalid_pricing_model():
    catalog = json.loads(json.dumps(BLANK_TEMPLATE))
    catalog["services"][0]["pricing_model"] = "made_up_model"
    catalog["services"][0]["name"] = "Real Service"
    problems = validate_catalog(catalog)
    assert any("pricing_model" in p for p in problems)


def test_validate_catalog_flags_negative_price():
    catalog = json.loads(json.dumps(BLANK_TEMPLATE))
    catalog["services"][0]["name"] = "Real Service"
    catalog["services"][0]["base_price_eur"] = -100
    problems = validate_catalog(catalog)
    assert any("negative" in p for p in problems)


def test_validate_catalog_empty_services_list():
    catalog = json.loads(json.dumps(BLANK_TEMPLATE))
    catalog["services"] = []
    problems = validate_catalog(catalog)
    assert any("services[] is empty" in p for p in problems)


def test_percentage_model_allows_zero_base_price():
    catalog = json.loads(json.dumps(BLANK_TEMPLATE))
    catalog["services"][0]["name"] = "Real Service"
    catalog["services"][0]["pricing_model"] = "percentage"
    catalog["services"][0]["base_price_eur"] = 0
    problems = validate_catalog(catalog)
    assert not any("base_price_eur = 0" in p for p in problems)
