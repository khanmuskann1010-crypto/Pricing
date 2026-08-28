"""
One-off manual browser verification script -- NOT part of the pytest suite.
Drives the live server (must already be running) through the real user
flow with Playwright and screenshots each screen so UI/JS bugs (broken
color classes, JS step-navigation, form validation, fetch calls) are
actually visible rather than just inferred from HTTP status codes.

Usage: python tests/manual_browser_check.py [base_url]
"""

import glob
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
OUT_DIR = Path(__file__).parent / "_screenshots"
OUT_DIR.mkdir(exist_ok=True)


def _launch_chromium(p):
    """Use the normal auto-managed browser; fall back to whatever chromium-*
    build is actually on disk if the installed Playwright package expects a
    revision that wasn't pre-provisioned (mismatched pip/browser versions)."""
    try:
        return p.chromium.launch()
    except Exception:
        candidates = sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux/chrome"))
        if not candidates:
            raise
        return p.chromium.launch(executable_path=candidates[-1])


def run():
    with sync_playwright() as p:
        browser = _launch_chromium(p)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: console_errors.append(f"pageerror: {exc}"))

        # 1. Landing page
        page.goto(BASE_URL + "/")
        page.screenshot(path=str(OUT_DIR / "01_landing.png"), full_page=True)

        # 2. Questionnaire -- step 1
        page.goto(BASE_URL + "/estimate")
        page.screenshot(path=str(OUT_DIR / "02_questionnaire_step1.png"), full_page=True)

        # Try clicking Next without selecting a service -- should NOT advance (native validation)
        page.click(".step.active [data-next]")
        page.screenshot(path=str(OUT_DIR / "03_step1_blocked_no_service.png"), full_page=True)
        step2_visible = page.is_visible("text=Tell us about the company")
        print(f"Step 2 visible after clicking Next with no service selected (should be False): {step2_visible}")

        # Select a service that supports seniority
        page.select_option("#service_id", label="Contingency Recruitment Search")
        page.click(".step.active [data-next]")
        page.screenshot(path=str(OUT_DIR / "04_step2_company.png"), full_page=True)

        page.select_option("#company_size_band", "mid")
        page.fill("#client_country", "France")
        page.click(".step.active [data-next]")
        page.screenshot(path=str(OUT_DIR / "05_step3_engagement.png"), full_page=True)

        seniority_visible = page.is_visible("#seniority-field")
        print(f"Seniority field visible for a seniority-supporting service (should be True): {seniority_visible}")

        page.select_option("#complexity", "high")
        page.select_option("#seniority", "senior")
        page.select_option("#engagement_type", "one_off")
        page.select_option("#urgency", "urgent")
        page.click(".step.active [data-next]")
        page.screenshot(path=str(OUT_DIR / "06_step4_price.png"), full_page=True)

        page.fill("#current_price", "18")
        page.click("#submit-btn")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=str(OUT_DIR / "07_results.png"), full_page=True)
        print(f"Landed on results page: {page.url}")
        print(f"Has 'Estimated market range': {page.is_visible('text=Estimated market range')}")

        # Lead capture form on results page
        page.fill('input[name="email"]', "browsercheck@example.com")
        page.click('#lead-form button[type="submit"]')
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT_DIR / "08_results_after_lead.png"), full_page=True)
        lead_status = page.inner_text("#lead-status")
        print(f"Lead status text: {lead_status!r}")

        # 3. Non-seniority service: seniority field should be hidden
        page.goto(BASE_URL + "/estimate")
        page.select_option("#service_id", label="Talent Assessment / Skills Audit")
        page.click(".step.active [data-next]")
        page.select_option("#company_size_band", "small")
        page.fill("#client_country", "Germany")
        page.click(".step.active [data-next]")
        seniority_hidden = not page.is_visible("#seniority-field")
        print(f"Seniority field hidden for a non-seniority service (should be True): {seniority_hidden}")
        page.screenshot(path=str(OUT_DIR / "09_non_seniority_service_step3.png"), full_page=True)

        # 4. Admin dashboard
        context = browser.new_context(http_credentials={"username": "admin", "password": "test123"})
        admin_page = context.new_page()
        admin_page.goto(BASE_URL + "/admin/")
        admin_page.wait_for_load_state("networkidle")
        admin_page.screenshot(path=str(OUT_DIR / "10_admin_dashboard.png"), full_page=True)
        print(f"Admin dashboard title visible: {admin_page.is_visible('text=Benchmark management')}")

        print(f"\nBrowser console errors captured: {console_errors if console_errors else 'none'}")
        browser.close()


if __name__ == "__main__":
    run()
