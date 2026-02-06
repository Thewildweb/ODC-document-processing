"""Tests for table extraction."""
import pytest
from pathlib import Path


FIXTURES_DIR = Path(__file__).parent / 'fixtures'


def test_table_extraction():
    """Test table extraction with pdfplumber."""
    from cpu_worker.src.tables import extract_tables

    # TODO: Add sample PDF with tables to fixtures/
    pdf_path = FIXTURES_DIR / 'with_tables.pdf'

    if not pdf_path.exists():
        pytest.skip("No sample PDF with tables available")

    with open(pdf_path, 'rb') as f:
        pdf_bytes = f.read()

    tables = extract_tables(pdf_bytes)

    assert len(tables) > 0
    for table in tables:
        assert table.headers
        assert table.rows
        assert table.row_count > 0
        assert table.col_count > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
