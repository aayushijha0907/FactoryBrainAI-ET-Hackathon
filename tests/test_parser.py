"""Tests for sample documents presence and basic readability."""

from pathlib import Path


def test_sample_pdfs_exist_and_non_empty() -> None:
    base = Path("sample_documents")
    for name in ("pump_manual.pdf", "inspection_report.pdf", "safety_sop.pdf"):
        path = base / name
        assert path.exists(), f"Missing {path}"
        assert path.stat().st_size > 100
