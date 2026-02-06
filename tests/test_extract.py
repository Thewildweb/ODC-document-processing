"""Tests for text extraction."""
import pytest
from pathlib import Path


# Test fixtures directory
FIXTURES_DIR = Path(__file__).parent / 'fixtures'


def test_pymupdf4llm_extract():
    """Test basic text extraction with pymupdf4llm."""
    from cpu_worker.src.extract import pymupdf4llm_extract

    # TODO: Add sample PDF to fixtures/
    pdf_path = FIXTURES_DIR / 'sample.pdf'

    if not pdf_path.exists():
        pytest.skip("No sample PDF available")

    with open(pdf_path, 'rb') as f:
        pdf_bytes = f.read()

    result = pymupdf4llm_extract(pdf_bytes)

    assert result.markdown
    assert result.page_count > 0
    assert result.extraction_method == 'pymupdf4llm'
    assert result.processing_time_ms > 0


def test_quality_assessment():
    """Test extraction quality assessment."""
    from cpu_worker.src.extract import _assess_quality

    # Good text
    good_text = "This is a well-formatted document with plenty of readable text. " * 100
    confidence, is_scanned = _assess_quality(good_text, 1)
    assert confidence > 0.7
    assert not is_scanned

    # Scanned (low text)
    scanned_text = "abc"
    confidence, is_scanned = _assess_quality(scanned_text, 10)
    assert confidence < 0.5
    assert is_scanned

    # Garbled
    garbled_text = "∆øß∑œ∫˜µ≤≥" * 200
    confidence, is_scanned = _assess_quality(garbled_text, 1)
    assert confidence < 0.7


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
