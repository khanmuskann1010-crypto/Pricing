"""
End-to-end MVP loop:

  python main.py --company "Acme Corp" --url "https://acme.com" \
      --need "hiring 5 engineers in Paris this quarter"

Produces: proposals/<company>_<date>.docx — a draft for you to review
and edit before sending. Nothing here auto-sends anything.
"""

import argparse
import json
import os
from datetime import date

from docx import Document
from docx.shared import Pt

from research import research_company
from generate_proposal import generate_proposal


def build_docx(company_name: str, proposal: dict, out_path: str):
    doc = Document()

    title = doc.add_heading(f"Proposal Draft — {company_name}", level=1)

    doc.add_heading("Situation", level=2)
    doc.add_paragraph(proposal.get("situation_summary", "(not generated)"))

    doc.add_heading("Recommended Services", level=2)
    for svc in proposal.get("recommended_services", []):
        p = doc.add_paragraph(style="List Bullet")
        run = p.add_run(f"{svc.get('service_name', 'Unnamed service')} — {svc.get('indicative_price', 'TBD')}")
        run.bold = True
        doc.add_paragraph(svc.get("rationale", ""))

    doc.add_heading("Next Step", level=2)
    doc.add_paragraph(proposal.get("next_step", "(not generated)"))

    gaps = proposal.get("gaps_to_confirm", [])
    if gaps:
        doc.add_heading("Gaps to confirm before sending", level=2)
        for gap in gaps:
            doc.add_paragraph(gap, style="List Bullet")

    if "raw_output" in proposal:
        doc.add_heading("Raw model output (JSON parse failed)", level=2)
        doc.add_paragraph(proposal["raw_output"])

    doc.save(out_path)


def main():
    parser = argparse.ArgumentParser(description="Generate a draft B2B proposal from a prospect URL + notes.")
    parser.add_argument("--company", required=True, help="Prospect company name")
    parser.add_argument("--url", default="", help="Prospect website URL")
    parser.add_argument("--need", default="", help="Free-text notes on what they seem to need")
    args = parser.parse_args()

    print(f"[1/3] Researching {args.company}...")
    research = research_company(args.company, args.url, args.need)
    if research.get("fetch_error"):
        print(f"  (warning: couldn't fetch site — {research['fetch_error']}. Continuing with notes only.)")

    print("[2/3] Drafting proposal...")
    with open("service_catalog.json") as f:
        catalog = json.load(f)
    proposal = generate_proposal(research, catalog)

    os.makedirs("proposals", exist_ok=True)
    safe_name = "".join(c if c.isalnum() else "_" for c in args.company)
    out_path = f"proposals/{safe_name}_{date.today().isoformat()}.docx"

    print(f"[3/3] Writing {out_path}...")
    build_docx(args.company, proposal, out_path)

    print(f"\nDone. Review and edit: {out_path}")


if __name__ == "__main__":
    main()
