"""
One-off manual mobile-viewport verification -- NOT part of the pytest
suite. The PRD (Section 11) explicitly requires mobile-responsive
design; this had never actually been checked in a real (simulated)
mobile viewport, only at a 1280x900 desktop size.

Usage: python tests/mobile_check.py [base_url]
"""

import glob
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
OUT_DIR = Path(__file__).parent / "_screenshots_mobile"
OUT_DIR.mkdir(exist_ok=True)

# iPhone SE-ish -- one of the narrowest viewports still in real use,
# so anything that survives this survives larger phones too.
VIEWPORT = {"width": 375, "height": 812}


def _launch_chromium(p):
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
        page = browser.new_page(viewport=VIEWPORT, is_mobile=True, has_touch=True)
        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        def check_horizontal_overflow(label: str):
            overflow = page.evaluate(
                "document.documentElement.scrollWidth > document.documentElement.clientWidth"
            )
            width = page.evaluate("document.documentElement.scrollWidth")
            print(f"[{label}] horizontal overflow: {overflow} (scrollWidth={width}, viewport=375)")

        page.goto(BASE_URL + "/")
        page.screenshot(path=str(OUT_DIR / "01_landing.png"), full_page=True)
        check_horizontal_overflow("landing")

        page.goto(BASE_URL + "/estimate")
        page.screenshot(path=str(OUT_DIR / "02_questionnaire_step1.png"), full_page=True)
        check_horizontal_overflow("questionnaire step1")

        page.select_option("#service_id", label="Contingency Recruitment Search")
        page.click(".step.active [data-next]")
        page.select_option("#company_size_band", "mid")
        page.fill("#client_country", "France")
        page.click(".step.active [data-next]")
        page.screenshot(path=str(OUT_DIR / "03_questionnaire_step3.png"), full_page=True)
        check_horizontal_overflow("questionnaire step3")

        page.select_option("#complexity", "high")
        page.select_option("#seniority", "senior")
        page.click(".step.active [data-next]")
        page.fill("#current_price", "18")
        page.click("#submit-btn")
        page.wait_for_load_state("networkidle")
        page.screenshot(path=str(OUT_DIR / "04_results.png"), full_page=True)
        check_horizontal_overflow("results")

        # Tap targets: buttons should be reasonably sized for touch (>=40px tall is a common minimum)
        for sel, label in [("#submit-btn", "submit-btn"), ("a[href='/estimate']", "header CTA")]:
            el = page.query_selector(sel)
            if el:
                box = el.bounding_box()
                if box:
                    print(f"[tap target] {label}: {box['width']:.0f}x{box['height']:.0f}px")

        context = browser.new_context(
            viewport=VIEWPORT, is_mobile=True, has_touch=True,
            http_credentials={"username": "admin", "password": "test123"},
        )
        admin_page = context.new_page()
        admin_page.goto(BASE_URL + "/admin/")
        admin_page.wait_for_load_state("networkidle")
        admin_page.screenshot(path=str(OUT_DIR / "05_admin.png"), full_page=True)
        admin_overflow = admin_page.evaluate(
            "document.documentElement.scrollWidth > document.documentElement.clientWidth"
        )
        print(f"[admin] horizontal overflow: {admin_overflow}")

        print(f"\nConsole errors: {console_errors if console_errors else 'none'}")
        browser.close()


if __name__ == "__main__":
    run()
