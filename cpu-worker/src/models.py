"""Data models for document processing."""
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class ExtractionResult(BaseModel):
    """Result of text extraction from PDF."""
    markdown: str
    page_count: int
    extraction_method: str  # 'pymupdf4llm', 'docling'
    is_scanned: bool
    confidence: float = Field(ge=0.0, le=1.0)
    processing_time_ms: int


class Entity(BaseModel):
    """Named entity extracted from text."""
    type: str  # 'ORG', 'PER', 'LOC', 'DATE', 'MONEY', 'IBAN', 'KVK', 'BSN', 'CPV'
    value: str
    normalized: Optional[str] = None
    start_char: int
    end_char: int
    confidence: float = Field(ge=0.0, le=1.0)


class TableData(BaseModel):
    """Extracted table data."""
    table_index: int
    page_number: int
    headers: List[str]
    rows: List[List[str]]
    row_count: int
    col_count: int


class SectionForLLM(BaseModel):
    """Text section flagged for LLM processing."""
    section_type: str  # 'award_criteria', 'requirements', 'summary'
    text: str
    start_char: int
    end_char: int


class ProcessingResult(BaseModel):
    """Complete result of CPU processing."""
    project: str
    document_id: str
    source_url: str
    filename: str

    # Extracted content
    markdown: str
    page_count: int
    extraction_method: str
    is_scanned: bool

    # Extracted data
    entities: List[Entity] = []
    tables: List[TableData] = []
    sections_for_llm: List[SectionForLLM] = []

    # Metadata
    processed_at: datetime = Field(default_factory=datetime.utcnow)
    processing_time_ms: int

    def to_ndjson_documents(self) -> str:
        """Convert to NDJSON for ClickHouse documents table."""
        doc = {
            'project': self.project,
            'document_id': self.document_id,
            'source_url': self.source_url,
            'filename': self.filename,
            'markdown': self.markdown,
            'page_count': self.page_count,
            'extraction_method': self.extraction_method,
            'is_scanned': self.is_scanned,
            'processed_at': self.processed_at.isoformat(),
            'processing_time_ms': self.processing_time_ms,
            'raw_result': self.model_dump_json()
        }
        import json
        return json.dumps(doc)

    def to_ndjson_entities(self) -> List[str]:
        """Convert entities to NDJSON for ClickHouse document_entities table."""
        import json
        result = []
        for entity in self.entities:
            ent = {
                'project': self.project,
                'document_id': self.document_id,
                'entity_type': entity.type,
                'entity_value': entity.value,
                'entity_normalized': entity.normalized or entity.value,
                'start_char': entity.start_char,
                'end_char': entity.end_char,
                'confidence': entity.confidence
            }
            result.append(json.dumps(ent))
        return result

    def to_ndjson_tables(self) -> List[str]:
        """Convert tables to NDJSON for ClickHouse document_tables table."""
        import json
        result = []
        for table in self.tables:
            tbl = {
                'project': self.project,
                'document_id': self.document_id,
                'table_index': table.table_index,
                'page_number': table.page_number,
                'headers': table.headers,
                'rows': json.dumps(table.rows),
                'row_count': table.row_count,
                'col_count': table.col_count
            }
            result.append(json.dumps(tbl))
        return result
