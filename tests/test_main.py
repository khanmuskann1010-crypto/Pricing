import sys

import pytest

import main
from main import _safe_filename, _unique_path, build_docx


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Acme Corp", "Acme_Corp"),
        ("Acme & Sons!!", "Acme___Sons"),
        ("   ", "prospect"),
        ("!!!", "prospect"),
        ("日本語のみ", "日本語のみ"),  # CJK letters count as alnum -- kept as-is
    ],
)
def test_safe_filename(name, expected):
    assert _safe_filename(name) == expected


def test_unique_path_avoids_overwrite(tmp_path):
    first = _unique_path(tmp_path, "Acme_2026-08-28", ".docx")
    first.write_text("draft 1")

    second = _unique_path(tmp_path, "Acme_2026-08-28", ".docx")
    assert second != first
    assert second.name == "Acme_2026-08-28_2.docx"

    second.write_text("draft 2")
    third = _unique_path(tmp_path, "Acme_2026-08-28", ".docx")
    assert third.name == "Acme_2026-08-28_3.docx"


def test_build_docx_writes_a_file(tmp_path):
    catalog = {"company_profile": {"name": "Our Co", "one_liner": "We help people."}}
    proposal = {
        "situation_summary": "Summary text.",
        "recommended_services": [
            {"service_name": "Search", "rationale": "fits", "indicative_price": "EUR 1000"}
        ],
        "next_step": "Call them.",
        "gaps_to_confirm": ["Confirm headcount."],
    }
    out_path = tmp_path / "test.docx"

    build_docx("Acme Corp", catalog, proposal, str(out_path))

    assert out_path.exists()
    assert out_path.stat().st_size > 0


def test_build_docx_handles_missing_services_gracefully(tmp_path):
    catalog = {"company_profile": {}}
    proposal = {"situation_summary": "", "recommended_services": [], "next_step": "", "gaps_to_confirm": []}
    out_path = tmp_path / "empty.docx"

    build_docx("Acme Corp", catalog, proposal, str(out_path))

    assert out_path.exists()


def test_main_end_to_end_with_mocks(tmp_path, monkeypatch):
    """Full CLI flow with research + Claude calls mocked out, using the real shipped catalog."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.chdir(main.Path(__file__).resolve().parent.parent)

    monkeypatch.setattr(
        main,
        "research_company",
        lambda name, url, notes: {
            "name": name,
            "url": url,
            "user_notes": notes,
            "homepage_text": "Acme builds widgets.",
            "about_text": "",
            "domain": "acme.com",
            "fetch_error": None,
        },
    )
    monkeypatch.setattr(
        main,
        "generate_proposal",
        lambda research, catalog: {
            "situation_summary": "They need widgets.",
            "recommended_services": [
                {
                    "service_id": "svc_contingency_search",
                    "service_name": "Contingency Recruitment Search",
                    "rationale": "Good fit.",
                    "indicative_price": "18% of first-year salary",
                }
            ],
            "next_step": "Schedule intro call.",
            "gaps_to_confirm": [],
        },
    )

    out_dir = tmp_path / "proposals"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "main.py",
            "--company",
            "Acme Corp",
            "--url",
            "https://acme.com",
            "--need",
            "hiring help",
            "--output-dir",
            str(out_dir),
        ],
    )

    main.main()

    files = list(out_dir.glob("*.docx"))
    assert len(files) == 1
    assert "Acme_Corp" in files[0].name


def test_main_exits_when_api_key_missing(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(main.Path(__file__).resolve().parent.parent)
    monkeypatch.setattr(sys, "argv", ["main.py", "--company", "Acme Corp"])

    with pytest.raises(SystemExit) as exc_info:
        main.main()
    assert exc_info.value.code == 1


def test_main_exits_on_empty_company(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(sys, "argv", ["main.py", "--company", "   "])

    with pytest.raises(SystemExit) as exc_info:
        main.main()
    assert exc_info.value.code == 1


def test_main_mock_mode_requires_no_api_key(tmp_path, monkeypatch):
    """--mock must work with zero credentials -- that's the whole point."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(main.Path(__file__).resolve().parent.parent)

    out_dir = tmp_path / "proposals"
    monkeypatch.setattr(
        sys, "argv", ["main.py", "--company", "Mock Co", "--mock", "--output-dir", str(out_dir)]
    )

    main.main()  # must not raise / exit despite no API key

    files = list(out_dir.glob("*.docx"))
    assert len(files) == 1
    assert "Mock_Co" in files[0].name


def test_main_mock_mode_output_is_clearly_labeled(tmp_path, monkeypatch):
    from docx import Document

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.chdir(main.Path(__file__).resolve().parent.parent)

    out_dir = tmp_path / "proposals"
    monkeypatch.setattr(
        sys, "argv", ["main.py", "--company", "Mock Co", "--mock", "--output-dir", str(out_dir)]
    )

    main.main()

    doc = Document(str(next(out_dir.glob("*.docx"))))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "MOCK" in full_text
