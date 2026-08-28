"""
End-to-end MVP loop:

  python main.py --company "Acme Corp" --url "https://acme.com" \
      --need "hiring 5 engineers in Paris this quarter"

Produces: proposals/<company>_<date>.docx - a draft for you to review
and edit before sending. Nothing here auto-sends anything.
"""

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from dotenv import load_dotenv

from catalog import CatalogError, load_catalog, validate_catalog
from generate_proposal import ProposalGenerationError, generate_mock_proposal, generate_proposal
from research import research_company

# Brand palette (emerald / gold) shared with the personal portfolio site.
EMERALD = RGBColor(0x0F, 0x51, 0x32)
GOLD = RGBColor(0xC9, 0xA2, 0x27)
GRAY = RGBColor(0x6B, 0x72, 0x80)


def _set_cell_shading(cell, hex_color: str):
    shd = cell._tc.get_or_add_tcPr().makeelement(qn("w:shd"), {qn("w:fill"): hex_color})
    cell._tc.get_or_add_tcPr().append(shd)


def build_docx(company_name: str, catalog: dict, proposal: dict, out_path: str, is_mock: bool = False):
    doc = Document()

    company_profile = catalog.get("company_profile", {})

    if is_mock:
        banner = doc.add_paragraph()
        banner_run = banner.add_run(
            "MOCK OUTPUT — generated with --mock, no Claude API call was made. "
            "Do not send to a real prospect."
        )
        banner_run.bold = True
        banner_run.font.color.rgb = RGBColor(0xB0, 0x2A, 0x2A)

    title = doc.add_heading(f"Proposal Draft — {company_name}", level=1)
    for run in title.runs:
        run.font.color.rgb = EMERALD

    meta = doc.add_paragraph()
    meta.add_run(f"Prepared {date.today().isoformat()}").italic = True
    meta.runs[0].font.color.rgb = GRAY
    meta.runs[0].font.size = Pt(10)

    if company_profile.get("one_liner"):
        sender = doc.add_paragraph()
        sender.add_run(
            f"From: {company_profile.get('name', 'Your Company')} — "
            f"{company_profile['one_liner']}"
        ).italic = True
        sender.runs[0].font.size = Pt(10)
        sender.runs[0].font.color.rgb = GRAY

    doc.add_paragraph()  # spacer

    h_situation = doc.add_heading("Situation", level=2)
    h_situation.runs[0].font.color.rgb = EMERALD
    doc.add_paragraph(proposal.get("situation_summary") or "(not generated)")

    h_services = doc.add_heading("Recommended Services", level=2)
    h_services.runs[0].font.color.rgb = EMERALD

    services = proposal.get("recommended_services", [])
    if services:
        table = doc.add_table(rows=1, cols=3)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Light Grid Accent 1"
        hdr = table.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text = "Service", "Why it fits", "Indicative price"
        for cell in hdr:
            for p in cell.paragraphs:
                for run in p.runs:
                    run.bold = True
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            _set_cell_shading(cell, "0F5132")

        for svc in services:
            row = table.add_row().cells
            row[0].text = svc.get("service_name", "Unnamed service")
            row[1].text = svc.get("rationale", "")
            row[2].text = svc.get("indicative_price", "TBD")
    else:
        doc.add_paragraph("(no services recommended - review the research input)")

    doc.add_paragraph()  # spacer

    h_next = doc.add_heading("Next Step", level=2)
    h_next.runs[0].font.color.rgb = EMERALD
    doc.add_paragraph(proposal.get("next_step") or "(not generated)")

    gaps = proposal.get("gaps_to_confirm", [])
    if gaps:
        h_gaps = doc.add_heading("Gaps to confirm before sending", level=2)
        h_gaps.runs[0].font.color.rgb = GOLD
        for gap in gaps:
            doc.add_paragraph(gap, style="List Bullet")

    if "raw_output" in proposal:
        h_raw = doc.add_heading("Raw model output (JSON parse failed)", level=2)
        h_raw.runs[0].font.color.rgb = GOLD
        doc.add_paragraph(proposal["raw_output"])

    footer_p = doc.add_paragraph()
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer_p.add_run(
        "DRAFT — for internal review only, not for external distribution."
    )
    footer_run.italic = True
    footer_run.font.size = Pt(9)
    footer_run.font.color.rgb = GRAY

    doc.save(out_path)


def _safe_filename(company_name: str) -> str:
    safe = "".join(c if c.isalnum() else "_" for c in company_name).strip("_")
    return safe or "prospect"


def _unique_path(directory: Path, stem: str, suffix: str) -> Path:
    """Never silently overwrite a previous draft for the same company/day."""
    candidate = directory / f"{stem}{suffix}"
    n = 2
    while candidate.exists():
        candidate = directory / f"{stem}_{n}{suffix}"
        n += 1
    return candidate


def main():
    parser = argparse.ArgumentParser(description="Generate a draft B2B proposal from a prospect URL + notes.")
    parser.add_argument("--company", required=True, help="Prospect company name")
    parser.add_argument("--url", default="", help="Prospect website URL")
    parser.add_argument("--need", default="", help="Free-text notes on what they seem to need")
    parser.add_argument("--catalog", default="service_catalog.json", help="Path to your service catalog JSON")
    parser.add_argument("--output-dir", default="proposals", help="Directory to write the .docx draft into")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Generate a proposal even if the catalog still has unfilled placeholder fields",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help=(
            "Skip the Claude API call entirely and use fake placeholder content "
            "instead. Free, no ANTHROPIC_API_KEY needed -- for testing the "
            "research -> docx pipeline only. Never send mock output to a prospect."
        ),
    )
    args = parser.parse_args()

    load_dotenv()

    if not args.company.strip():
        print("Error: --company cannot be empty.", file=sys.stderr)
        sys.exit(1)

    if not args.mock and not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "Error: ANTHROPIC_API_KEY is not set. Copy .env.example to .env and "
            "fill it in, or export ANTHROPIC_API_KEY in your shell. "
            "(Or pass --mock to test without a key -- see README.)",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        catalog = load_catalog(args.catalog)
    except CatalogError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    problems = validate_catalog(catalog)
    if problems:
        print("Catalog warnings:")
        for p in problems:
            print(f"  - {p}")
        if not catalog.get("services"):
            print("\nCannot continue: no usable services in the catalog.", file=sys.stderr)
            sys.exit(1)
        if not args.force:
            print(
                "\nFix these in your catalog first, or re-run with --force to "
                "generate anyway (the draft will likely need heavier edits)."
            )
            sys.exit(1)
        print("\n--force set: continuing despite warnings above.\n")

    print(f"[1/3] Researching {args.company}...")
    research = research_company(args.company, args.url, args.need)
    if research.get("fetch_error"):
        print(f"  (warning: couldn't fetch site - {research['fetch_error']}. Continuing with notes only.)")

    if args.mock:
        print("[2/3] Drafting proposal... (--mock: skipping the Claude API call)")
        proposal = generate_mock_proposal(research, catalog)
    else:
        print("[2/3] Drafting proposal...")
        try:
            proposal = generate_proposal(research, catalog)
        except ProposalGenerationError as e:
            print(f"\nError generating proposal: {e}", file=sys.stderr)
            sys.exit(1)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{_safe_filename(args.company)}_{date.today().isoformat()}"
    out_path = _unique_path(output_dir, stem, ".docx")

    print(f"[3/3] Writing {out_path}...")
    build_docx(args.company, catalog, proposal, str(out_path), is_mock=args.mock)

    if "raw_output" in proposal:
        print(
            "\nNote: the model's response wasn't valid JSON - the raw text was "
            "included in the doc under 'Raw model output' instead of being lost. "
            "Review that section before sending."
        )

    if args.mock:
        print(f"\nDone (MOCK). This is placeholder content, not a real draft: {out_path}")
    else:
        print(f"\nDone. Review and edit: {out_path}")


if __name__ == "__main__":
    main()
