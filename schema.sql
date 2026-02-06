-- ClickHouse schema for ODC Document Processing Service

-- Main documents table
CREATE TABLE IF NOT EXISTS documents (
    project String,            -- 'aanbestedingen', 'insolventies', etc.
    document_id String,        -- unique ID (from source project)
    source_url String,         -- original URL
    filename String,

    -- Extracted content
    markdown String,           -- full markdown text
    page_count UInt16,
    extraction_method String,  -- 'pymupdf4llm', 'docling'
    is_scanned Bool,

    -- Metadata
    processed_at DateTime64(3),
    processing_time_ms UInt32,

    -- Raw JSON for complete processing output
    raw_result String          -- JSON blob
) ENGINE = MergeTree()
ORDER BY (project, document_id);

-- Named entities table
CREATE TABLE IF NOT EXISTS document_entities (
    project String,
    document_id String,
    entity_type String,        -- 'ORG', 'PER', 'LOC', 'DATE', 'MONEY', 'IBAN', 'KVK', 'BSN', 'CPV'
    entity_value String,
    entity_normalized String,  -- cleaned/normalized value
    start_char UInt32,
    end_char UInt32,
    confidence Float32
) ENGINE = MergeTree()
ORDER BY (project, document_id, entity_type);

-- Extracted tables
CREATE TABLE IF NOT EXISTS document_tables (
    project String,
    document_id String,
    table_index UInt16,        -- which table in the document
    page_number UInt16,
    headers Array(String),
    rows String,               -- JSON array of arrays
    row_count UInt16,
    col_count UInt16
) ENGINE = MergeTree()
ORDER BY (project, document_id, table_index);

-- Document embeddings (for GPU worker - Phase 3)
CREATE TABLE IF NOT EXISTS document_embeddings (
    project String,
    document_id String,
    chunk_index UInt16,        -- 0 = full doc, 1+ = chunks
    chunk_text String,
    embedding Array(Float32),  -- 768 or 1024 dimensions
    model String               -- 'e5-nl' etc.
) ENGINE = MergeTree()
ORDER BY (project, document_id, chunk_index);

-- LLM extractions (for GPU worker - Phase 4)
CREATE TABLE IF NOT EXISTS document_llm_extractions (
    project String,
    document_id String,
    section_type String,       -- 'award_criteria', 'requirements', 'summary'
    prompt_template String,
    input_text String,
    output_text String,
    model String,              -- '14b-model-name'
    tokens_used UInt32
) ENGINE = MergeTree()
ORDER BY (project, document_id, section_type);

-- S3Queue table for auto-ingestion from MinIO enriched/ folders
-- This will automatically consume NDJSON files from MinIO
CREATE TABLE IF NOT EXISTS s3queue_documents (
    project String,
    document_id String,
    source_url String,
    filename String,
    markdown String,
    page_count UInt16,
    extraction_method String,
    is_scanned Bool,
    processed_at DateTime64(3),
    processing_time_ms UInt32,
    raw_result String
) ENGINE = S3Queue('http://minio:9000/documents/*/enriched/*.ndjson', 'minioadmin', 'minioadmin', 'JSONEachRow')
SETTINGS
    mode = 'unordered',
    s3queue_processing_threads_num = 2;

-- Materialized view to insert from S3Queue to documents table
CREATE MATERIALIZED VIEW IF NOT EXISTS s3queue_documents_mv TO documents AS
SELECT
    project,
    document_id,
    source_url,
    filename,
    markdown,
    page_count,
    extraction_method,
    is_scanned,
    processed_at,
    processing_time_ms,
    raw_result
FROM s3queue_documents;

-- Similar setup for entities and tables
CREATE TABLE IF NOT EXISTS s3queue_entities (
    project String,
    document_id String,
    entity_type String,
    entity_value String,
    entity_normalized String,
    start_char UInt32,
    end_char UInt32,
    confidence Float32
) ENGINE = S3Queue('http://minio:9000/documents/*/enriched/*.ndjson', 'minioadmin', 'minioadmin', 'JSONEachRow')
SETTINGS
    mode = 'unordered',
    s3queue_processing_threads_num = 2;

CREATE MATERIALIZED VIEW IF NOT EXISTS s3queue_entities_mv TO document_entities AS
SELECT * FROM s3queue_entities WHERE entity_type != '';

CREATE TABLE IF NOT EXISTS s3queue_tables (
    project String,
    document_id String,
    table_index UInt16,
    page_number UInt16,
    headers Array(String),
    rows String,
    row_count UInt16,
    col_count UInt16
) ENGINE = S3Queue('http://minio:9000/documents/*/enriched/*.ndjson', 'minioadmin', 'minioadmin', 'JSONEachRow')
SETTINGS
    mode = 'unordered',
    s3queue_processing_threads_num = 2;

CREATE MATERIALIZED VIEW IF NOT EXISTS s3queue_tables_mv TO document_tables AS
SELECT * FROM s3queue_tables WHERE table_index IS NOT NULL;

-- Indexes for common queries
-- Search by entity value
ALTER TABLE document_entities ADD INDEX IF NOT EXISTS idx_entity_value entity_value TYPE tokenbf_v1(32768, 3, 0) GRANULARITY 1;

-- Search by entity type
ALTER TABLE document_entities ADD INDEX IF NOT EXISTS idx_entity_type entity_type TYPE set(100) GRANULARITY 1;

-- Full-text search on markdown (using bloom filter)
ALTER TABLE documents ADD INDEX IF NOT EXISTS idx_markdown_bf markdown TYPE tokenbf_v1(32768, 3, 0) GRANULARITY 1;
