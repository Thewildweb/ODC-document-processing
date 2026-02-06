"""Text extraction from PDF documents."""
import time
import logging
from io import BytesIO
from typing import Tuple

import pymupdf4llm
from docling.document_converter import DocumentConverter

from .models import ExtractionResult

logger = logging.getLogger(__name__)


def _assess_quality(text: str, page_count: int) -> Tuple[float, bool]:
    """
    Assess extraction quality and determine if document is scanned.

    Returns:
        (confidence_score, is_scanned)
    """
    if not text or len(text.strip()) < 100:
        return 0.0, True

    # Check for signs of poor extraction
    chars_per_page = len(text) / max(page_count, 1)

    # Very low text per page suggests scanned doc
    if chars_per_page < 50:
        return 0.2, True

    # Check for garbled text (high ratio of non-alphanumeric)
    alphanumeric = sum(c.isalnum() or c.isspace() for c in text)
    garbled_ratio = 1.0 - (alphanumeric / len(text))

    if garbled_ratio > 0.5:
        return 0.3, False

    # Good extraction
    confidence = min(1.0, chars_per_page / 1000.0)  # Cap at 1.0
    return max(0.7, confidence), False


def pymupdf4llm_extract(pdf_bytes: bytes) -> ExtractionResult:
    """
    Extract text using pymupdf4llm (fast path).

    Args:
        pdf_bytes: PDF file content

    Returns:
        ExtractionResult with markdown and metadata
    """
    start_time = time.time()

    try:
        # Write bytes to temporary file-like object
        pdf_file = BytesIO(pdf_bytes)

        # Extract markdown
        md_text = pymupdf4llm.to_markdown(pdf_file)

        # Count pages (rough estimate from markdown)
        page_count = md_text.count('-----')  # Page breaks
        if page_count == 0:
            page_count = 1

        # Assess quality
        confidence, is_scanned = _assess_quality(md_text, page_count)

        processing_time = int((time.time() - start_time) * 1000)

        logger.info(
            f"pymupdf4llm extraction: {page_count} pages, "
            f"{len(md_text)} chars, confidence={confidence:.2f}, "
            f"scanned={is_scanned}, time={processing_time}ms"
        )

        return ExtractionResult(
            markdown=md_text,
            page_count=page_count,
            extraction_method='pymupdf4llm',
            is_scanned=is_scanned,
            confidence=confidence,
            processing_time_ms=processing_time
        )

    except Exception as e:
        logger.error(f"pymupdf4llm extraction failed: {e}")
        processing_time = int((time.time() - start_time) * 1000)
        return ExtractionResult(
            markdown='',
            page_count=0,
            extraction_method='pymupdf4llm',
            is_scanned=True,
            confidence=0.0,
            processing_time_ms=processing_time
        )


def docling_extract(pdf_bytes: bytes) -> ExtractionResult:
    """
    Extract text using Docling (fallback for scanned/complex PDFs).

    Args:
        pdf_bytes: PDF file content

    Returns:
        ExtractionResult with markdown and metadata
    """
    start_time = time.time()

    try:
        # Write bytes to temporary file
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(pdf_bytes)
            tmp_path = tmp.name

        # Initialize converter
        converter = DocumentConverter()

        # Convert PDF
        result = converter.convert(tmp_path)

        # Extract markdown
        md_text = result.document.export_to_markdown()

        # Get page count
        page_count = len(result.document.pages)

        # Assess quality
        confidence, is_scanned = _assess_quality(md_text, page_count)

        processing_time = int((time.time() - start_time) * 1000)

        logger.info(
            f"Docling extraction: {page_count} pages, "
            f"{len(md_text)} chars, confidence={confidence:.2f}, "
            f"scanned={is_scanned}, time={processing_time}ms"
        )

        # Clean up temp file
        import os
        os.unlink(tmp_path)

        return ExtractionResult(
            markdown=md_text,
            page_count=page_count,
            extraction_method='docling',
            is_scanned=is_scanned,
            confidence=confidence,
            processing_time_ms=processing_time
        )

    except Exception as e:
        logger.error(f"Docling extraction failed: {e}")
        processing_time = int((time.time() - start_time) * 1000)
        return ExtractionResult(
            markdown='',
            page_count=0,
            extraction_method='docling',
            is_scanned=True,
            confidence=0.0,
            processing_time_ms=processing_time
        )


def extract_text(pdf_bytes: bytes) -> ExtractionResult:
    """
    Extract text from PDF with tiered approach.

    1. Try fast path (pymupdf4llm)
    2. If poor quality, fall back to Docling

    Args:
        pdf_bytes: PDF file content

    Returns:
        ExtractionResult with best available extraction
    """
    # Try fast path first
    result = pymupdf4llm_extract(pdf_bytes)

    # If quality is poor or document is scanned, try Docling
    if result.confidence < 0.7 or result.is_scanned:
        logger.info("Fast path quality insufficient, trying Docling...")
        docling_result = docling_extract(pdf_bytes)

        # Use Docling result if it's better
        if docling_result.confidence > result.confidence:
            return docling_result

    return result
