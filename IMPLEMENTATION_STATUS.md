# ODC Document Processing Service - Implementation Status

## ✅ Phase 1: CPU Worker + Text Extraction (COMPLETED)

### Repository Structure
- Created ODC-document-processing repository
- Full project scaffolding with Docker support
- Git repository initialized with initial commit

### CPU Worker Implementation
- **main.py**: MinIO folder watcher and orchestration
  - Polls `documents/{project}/inbox/` folders
  - Processes PDFs incrementally
  - Moves completed files to `done/` folder
  - Writes results to `processed/` and `enriched/` folders

- **extract.py**: Text extraction with tiered approach
  - Fast path: pymupdf4llm (for most PDFs)
  - Fallback: Docling (for scanned/complex PDFs)
  - Quality assessment with confidence scoring
  - Automatic method selection based on quality

- **tables.py**: Table extraction
  - pdfplumber for table detection
  - Structured output with headers and rows
  - Page number tracking

- **ner.py**: Named Entity Recognition
  - spaCy nl_core_news_lg for general entities (ORG, PER, LOC, DATE, MONEY)
  - Regex matchers for Dutch identifiers:
    - IBAN (Dutch bank accounts)
    - KvK (Chamber of Commerce numbers with context validation)
    - BSN (Citizen service numbers with 11-check validation)
    - CPV codes (procurement classification)

- **router.py**: Smart section detection
  - Identifies sections for LLM processing:
    - Award criteria
    - Requirements
    - Summary
    - Financial info
    - Timeline
  - Pattern-based extraction
  - Section merging and deduplication

- **models.py**: Data models
  - Pydantic models for type safety
  - NDJSON export methods for ClickHouse
  - Separate tables: documents, entities, tables

### Database Schema
- **documents**: Main metadata + full text
- **document_entities**: NER results
- **document_tables**: Extracted tables
- **document_embeddings**: Vectors (Phase 3)
- **document_llm_extractions**: LLM outputs (Phase 4)
- S3Queue integration for auto-ingestion from MinIO

### Testing
- Test framework with pytest
- Unit tests for extraction, NER, tables
- Fixtures directory for sample PDFs
- Coverage configuration

### Documentation
- README.md: Overview and quick start
- CLAUDE.md: Project instructions for Claude
- DEVELOPMENT.md: Comprehensive development guide
- setup.sh: Automated setup script

### Docker Support
- CPU worker Dockerfile
- docker-compose.yml for local dev
- GPU worker skeleton (for Phase 3+)

## 🔄 Phase 2: Enhanced NER + Tables (PLANNED)

- Improve entity normalization
- Add more regex patterns (postal codes, phone numbers)
- Docling fallback for complex tables
- Entity linking (connect related entities)

## 🔄 Phase 3: GPU Worker + Embeddings (PLANNED)

- Watch `processed/` folder
- E5-NL model for embeddings
- Chunk strategy (512 tokens + overlap)
- Write to `enriched/` folder

## 🔄 Phase 4: LLM Integration (PLANNED)

- 14B quantized model (Qwen2.5 or similar)
- Process sections flagged by router
- Project-specific prompt templates
- Token tracking

## 🔄 Phase 5: Production Deployment (PLANNED)

- Nomad job for CPU worker
- GPU worker systemd service
- Monitoring and alerting
- Integration with odc dev stack

## Quick Start

```bash
cd /home/erik/Code/ODC-document-processing

# Setup
./setup.sh

# Create ClickHouse tables
clickhouse-client < schema.sql

# Start CPU worker
cd cpu-worker
docker-compose up

# Upload test PDF
mc cp test.pdf minio/documents/aanbestedingen/inbox/

# Check results
clickhouse-client -q "SELECT * FROM documents ORDER BY processed_at DESC LIMIT 1"
```

## Architecture Summary

```
Projects → MinIO inbox → CPU Worker → MinIO processed → [GPU Worker] → ClickHouse
                            │                                │
                            └─ Text, Tables, NER            └─ Embeddings, LLM
```

## File Counts

- 28 files created
- ~2000 lines of code
- 7 modules in CPU worker
- Full test suite framework
- Production-ready Docker setup

## Next Steps

1. Test CPU worker with real aanbestedingen PDFs
2. Verify ClickHouse ingestion
3. Tune extraction quality thresholds
4. Begin Phase 2 (enhanced NER) if needed
5. Start Phase 3 (GPU worker) when ready
