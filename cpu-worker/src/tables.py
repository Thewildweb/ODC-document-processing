"""Table extraction from PDF documents."""
import logging
from typing import List
import pdfplumber
from io import BytesIO

from .models import TableData

logger = logging.getLogger(__name__)


def extract_tables_pdfplumber(pdf_bytes: bytes) -> List[TableData]:
    """
    Extract tables using pdfplumber.

    Args:
        pdf_bytes: PDF file content

    Returns:
        List of extracted tables
    """
    tables = []
    table_index = 0

    try:
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                page_tables = page.extract_tables()

                for table in page_tables:
                    if not table or len(table) < 2:
                        continue

                    # First row is typically headers
                    headers = [str(cell or '').strip() for cell in table[0]]
                    rows = []

                    for row in table[1:]:
                        row_data = [str(cell or '').strip() for cell in row]
                        rows.append(row_data)

                    if rows:  # Only add if we have data rows
                        tables.append(TableData(
                            table_index=table_index,
                            page_number=page_num,
                            headers=headers,
                            rows=rows,
                            row_count=len(rows),
                            col_count=len(headers)
                        ))
                        table_index += 1

        logger.info(f"Extracted {len(tables)} tables using pdfplumber")

    except Exception as e:
        logger.error(f"pdfplumber table extraction failed: {e}")

    return tables


def extract_tables(pdf_bytes: bytes) -> List[TableData]:
    """
    Extract tables from PDF.

    Currently uses pdfplumber. Can be extended to try Docling as fallback.

    Args:
        pdf_bytes: PDF file content

    Returns:
        List of extracted tables
    """
    return extract_tables_pdfplumber(pdf_bytes)
