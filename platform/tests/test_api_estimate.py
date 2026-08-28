import base64


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_landing_page_loads(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Get your B2B price benchmark" in resp.text


def test_questionnaire_page_lists_seeded_services(client):
    resp = client.get("/estimate")
    assert resp.status_code == 200
    assert "Contingency Recruitment Search" in resp.text


def test_api_estimate_happy_path(client, a_service):
    resp = client.post(
        "/api/estimate",
        json={
            "service_id": a_service.id,
            "company_size_band": "mid",
            "client_country": "France",
            "complexity": "medium",
            "seniority": "senior",
            "engagement_type": "one_off",
            "urgency": "standard",
            "current_price": 3800,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["service_id"] == a_service.id
    assert body["price_low"] < body["price_typical"] < body["price_high"]
    assert body["confidence"] in ("low", "medium", "high")
    assert len(body["drivers"]) >= 4
    assert body["calculation_version"]


def test_api_estimate_fallback_service_has_lower_confidence(client, a_flat_service):
    """A service with zero exact Benchmark rows should fall back to service-level range."""
    resp = client.post(
        "/api/estimate",
        json={
            "service_id": a_flat_service.id,
            "company_size_band": "micro",
            "client_country": "Wakanda",  # unmapped -> geography tier "other"
        },
    )
    assert resp.status_code == 200
    assert resp.json()["confidence"] == "low"


def test_api_estimate_omits_seniority_driver_for_non_seniority_service(client, a_flat_service):
    """A service that doesn't price by seniority shouldn't show a fake 'baseline' driver for it."""
    resp = client.post(
        "/api/estimate",
        json={"service_id": a_flat_service.id, "company_size_band": "small", "client_country": "France", "seniority": "senior"},
    )
    assert resp.status_code == 200
    dimensions = [d["dimension"] for d in resp.json()["drivers"]]
    assert "seniority" not in dimensions


def test_api_estimate_unknown_service_404(client):
    resp = client.post(
        "/api/estimate",
        json={"service_id": 999999, "company_size_band": "small", "client_country": "France"},
    )
    assert resp.status_code == 404


def test_api_estimate_invalid_size_band_422(client, a_service):
    resp = client.post(
        "/api/estimate",
        json={"service_id": a_service.id, "company_size_band": "gigantic", "client_country": "France"},
    )
    assert resp.status_code == 422


def test_api_estimate_negative_current_price_422(client, a_service):
    resp = client.post(
        "/api/estimate",
        json={
            "service_id": a_service.id,
            "company_size_band": "small",
            "client_country": "France",
            "current_price": -100,
        },
    )
    assert resp.status_code == 422


def test_full_html_form_flow_prg_redirect(client, a_service):
    resp = client.post(
        "/estimate/submit",
        data={
            "service_id": a_service.id,
            "company_size_band": "small",
            "client_country": "France",
            "complexity": "medium",
            "seniority": "mid",
            "engagement_type": "one_off",
            "urgency": "standard",
            "current_price": "",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"].startswith("/results/")

    results_resp = client.get(resp.headers["location"])
    assert results_resp.status_code == 200
    assert "Estimated market range" in results_resp.text
    assert a_service.name in results_resp.text


def test_html_form_flow_with_unparseable_current_price_fails_soft(client, a_service):
    """A garbage current_price shouldn't crash the form -- just gets ignored."""
    resp = client.post(
        "/estimate/submit",
        data={
            "service_id": a_service.id,
            "company_size_band": "small",
            "client_country": "France",
            "current_price": "not-a-number",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303


def test_results_page_unknown_id_404(client):
    resp = client.get("/results/9999999")
    assert resp.status_code == 404


def test_create_lead(client, a_service):
    estimate_resp = client.post(
        "/api/estimate",
        json={"service_id": a_service.id, "company_size_band": "small", "client_country": "France"},
    )
    estimate_id = estimate_resp.json()["id"]

    resp = client.post(
        "/api/leads",
        json={"email": "prospect@example.com", "estimate_id": estimate_id, "request_type": "deeper_benchmark"},
    )
    assert resp.status_code == 201


def test_create_lead_invalid_email_422(client):
    resp = client.post("/api/leads", json={"email": "not-an-email"})
    assert resp.status_code == 422


def test_admin_requires_auth(client):
    """No Authorization header at all -- must be 401, not a silent pass-through."""
    resp = client.get("/admin/")
    assert resp.status_code == 401


def test_admin_wrong_credentials_rejected(client):
    resp = client.get("/admin/", auth=("admin", "wrong-password"))
    assert resp.status_code == 401


def test_admin_disabled_when_password_unset(client, monkeypatch):
    """
    Regression test: HTTPBasic's default auto_error=True used to raise its
    own 401 before require_admin's body ran, which meant a plain request
    with zero credentials never reached (and never revealed) the "admin is
    disabled" check -- only a request that already attempted some
    credentials did. Must fire on a bare, credential-less request too.
    """
    monkeypatch.setattr("app.routers.admin.ADMIN_PASSWORD", "")
    resp = client.get("/admin/")  # no Authorization header at all
    assert resp.status_code == 503
    assert "disabled" in resp.json()["detail"].lower()


def test_admin_dashboard_loads_with_auth(client, admin_auth_header):
    resp = client.get("/admin/", headers=admin_auth_header)
    assert resp.status_code == 200
    assert "Benchmark management" in resp.text


def test_admin_add_edit_delete_benchmark(client, admin_auth_header, a_service, db):
    from app.models import Benchmark

    create_resp = client.post(
        "/admin/benchmarks",
        headers=admin_auth_header,
        data={
            "service_id": a_service.id,
            "geography_tier": "north_america",
            "company_size_band": "large",
            "price": 999,
            "reliability": 2,
        },
        follow_redirects=False,
    )
    assert create_resp.status_code == 303

    row = db.query(Benchmark).filter_by(service_id=a_service.id, geography_tier="north_america", company_size_band="large").one()
    assert row.price == 999

    update_resp = client.post(
        f"/admin/benchmarks/{row.id}/update",
        headers=admin_auth_header,
        data={"price": 1234, "reliability": 4},
        follow_redirects=False,
    )
    assert update_resp.status_code == 303
    db.refresh(row)
    assert row.price == 1234
    assert row.reliability == 4

    row_id = row.id
    delete_resp = client.post(f"/admin/benchmarks/{row_id}/delete", headers=admin_auth_header, follow_redirects=False)
    assert delete_resp.status_code == 303
    # A fresh query (not .get(), which raises ObjectDeletedError for a
    # stale identity-mapped instance) confirms it's actually gone.
    assert db.query(Benchmark).filter_by(id=row_id).first() is None


def test_admin_write_rejects_cross_origin_request(client, a_service, db):
    """
    CSRF regression test: valid Basic Auth credentials alone must not be
    enough. A request carrying a foreign Origin -- exactly what a
    cross-site auto-submitting form would send, riding the browser's
    cached credentials -- must be rejected even though the credentials
    themselves are correct.
    """
    from app.config import ADMIN_PASSWORD, ADMIN_USERNAME
    from app.models import Benchmark

    token = base64.b64encode(f"{ADMIN_USERNAME}:{ADMIN_PASSWORD}".encode()).decode()
    before_count = db.query(Benchmark).filter_by(service_id=a_service.id, geography_tier="other", company_size_band="micro").count()

    resp = client.post(
        "/admin/benchmarks",
        headers={"Authorization": f"Basic {token}", "Origin": "https://evil.example.com"},
        data={
            "service_id": a_service.id,
            "geography_tier": "other",
            "company_size_band": "micro",
            "price": 1,
            "reliability": 1,
        },
        follow_redirects=False,
    )
    assert resp.status_code == 403

    after_count = db.query(Benchmark).filter_by(service_id=a_service.id, geography_tier="other", company_size_band="micro").count()
    assert after_count == before_count  # nothing was actually written


def test_admin_write_rejects_missing_origin_and_referer(client, a_service):
    """A request with valid credentials but no Origin/Referer at all is also rejected."""
    from app.config import ADMIN_PASSWORD, ADMIN_USERNAME

    token = base64.b64encode(f"{ADMIN_USERNAME}:{ADMIN_PASSWORD}".encode()).decode()
    resp = client.post(
        "/admin/benchmarks",
        headers={"Authorization": f"Basic {token}"},  # no Origin, no Referer
        data={
            "service_id": a_service.id,
            "geography_tier": "other",
            "company_size_band": "micro",
            "price": 1,
            "reliability": 1,
        },
        follow_redirects=False,
    )
    assert resp.status_code == 403
