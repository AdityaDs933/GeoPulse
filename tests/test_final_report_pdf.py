"""
Unit tests for Week 4 Day 4: Final Publication PDF Report Generator.
"""

import PyPDF2
from scripts.generate_final_report_pdf import build_final_report_pdf


def test_build_final_report_pdf(tmp_path):
    out_pdf = tmp_path / "GeoPulse_Final_Project_Report.pdf"
    result = build_final_report_pdf(out_pdf)
    assert result.exists()
    assert result.stat().st_size > 50_000

    with open(result, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        assert len(reader.pages) >= 3
        first_page_text = reader.pages[0].extract_text()
        assert "GeoPulse" in first_page_text
        assert "Infotact Solutions" in first_page_text
