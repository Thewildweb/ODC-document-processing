# Development Guide

## Setup

```bash
# Clone repository
git clone https://github.com/openstate/ODC-document-processing.git
cd ODC-document-processing

# Run setup script
./setup.sh

# Or manual setup:
python3 -m venv venv
source venv/bin/activate
cd cpu-worker
pip install -r requirements.txt
python -m spacy download nl_core_news_lg
```

## Local Development

### CPU Worker

```bash
cd cpu-worker

# Copy environment file
cp ../.env.example ../.env
# Edit .env with your MinIO/ClickHouse settings

# Option 1: Docker Compose (recommended)
docker-compose up

# Option 2: Direct Python (for debugging)
source ../venv/bin/activate
python -m src.main
```

### Testing

```bash
# Run tests
pytest tests/ -v

# Run specific test
pytest tests/test_ner.py -v

# With coverage
pytest tests/ --cov=cpu_worker.src --cov-report=html
```

### Adding Test PDFs

Place sample PDFs in `tests/fixtures/` for testing:

```bash
# Download a sample public procurement PDF
wget -O tests/fixtures/sample.pdf "https://example.com/sample.pdf"
```

## Project Structure

```
ODC-document-processing/
├── cpu-worker/           # CPU-based processing
│   ├── src/
│   │   ├── main.py       # MinIO watcher and orchestration
│   │   ├── extract.py    # Text extraction (pymupdf4llm + Docling)
│   │   ├── tables.py     # Table extraction (pdfplumber)
│   │   ├── ner.py        # Named Entity Recognition
│   │   ├── router.py     # Smart section detection
│   │   └── models.py     # Data models
│   ├── Dockerfile
│   └── requirements.txt
│
├── gpu-worker/           # GPU-based processing (Phase 3+)
│   ├── src/
│   │   ├── main.py       # MinIO watcher
│   │   ├── embeddings.py # E5-NL embeddings
│   │   └── llm.py        # LLM inference
│   └── requirements.txt
│
├── tests/                # Test suite
│   ├── test_extract.py
│   ├── test_tables.py
│   ├── test_ner.py
│   └── fixtures/         # Test PDFs (not in git)
│
└── schema.sql            # ClickHouse schema
```

## MinIO Folder Structure

```
documents/
├── aanbestedingen/
│   ├── inbox/           # Upload PDFs here
│   ├── done/            # Processed PDFs (archived)
│   ├── processed/       # CPU worker output (JSON + MD)
│   └── enriched/        # GPU worker output (NDJSON)
└── [other projects]/
```

## Processing Pipeline

1. **Upload**: Place PDF in `documents/{project}/inbox/`
2. **CPU Worker**:
   - Extracts text using pymupdf4llm (fast) or Docling (fallback)
   - Extracts tables using pdfplumber
   - Runs NER (spaCy + regex matchers)
   - Detects sections for LLM processing
   - Writes to `processed/` (JSON + markdown)
   - Writes to `enriched/` (NDJSON for ClickHouse)
   - Moves PDF to `done/`
3. **ClickHouse**: Auto-ingests NDJSON via S3Queue
4. **GPU Worker** (Phase 3+): Generates embeddings, runs LLM

## Debugging

### Check MinIO folders

```bash
# List inbox
mc ls minio/documents/aanbestedingen/inbox/

# Upload test PDF
mc cp test.pdf minio/documents/aanbestedingen/inbox/
```

### Check ClickHouse data

```sql
-- View processed documents
SELECT project, document_id, page_count, extraction_method
FROM documents
ORDER BY processed_at DESC
LIMIT 10;

-- View extracted entities
SELECT document_id, entity_type, COUNT(*) as count
FROM document_entities
WHERE project = 'aanbestedingen'
GROUP BY document_id, entity_type;

-- View extracted tables
SELECT document_id, table_index, row_count, col_count
FROM document_tables
WHERE project = 'aanbestedingen';
```

### View worker logs

```bash
# Docker Compose
docker-compose logs -f cpu-worker

# Direct Python
# Logs go to stdout with JSON format
```

## Common Issues

### spaCy model not found

```bash
python -m spacy download nl_core_news_lg
```

### MinIO connection refused

Check that MinIO is running and endpoint is correct in `.env`:

```bash
mc alias set minio http://localhost:9000 minioadmin minioadmin
mc ls minio/
```

### ClickHouse S3Queue not consuming

Check S3Queue settings and ensure files are in correct format:

```sql
SELECT * FROM system.s3queue_settings;
SELECT * FROM system.s3queue WHERE database = 'default';
```

## Adding New Features

### Add new entity type

1. Add pattern to `cpu-worker/src/ner.py` `PATTERNS`
2. Add extraction logic to `_extract_regex_entities()`
3. Add test to `tests/test_ner.py`

### Add new section type

1. Add patterns to `cpu-worker/src/router.py` `SECTION_PATTERNS`
2. Test with sample PDFs

### Add new extraction method

1. Implement in `cpu-worker/src/extract.py`
2. Add to tiered approach in `extract_text()`
3. Add test to `tests/test_extract.py`

## Deployment

### CPU Worker (Nomad)

```hcl
job "docproc-cpu-worker" {
  datacenters = ["dc1"]

  group "worker" {
    count = 2

    task "cpu-worker" {
      driver = "docker"

      config {
        image = "odc/docproc-worker:latest"
      }

      env {
        MINIO_ENDPOINT = "minio.service.consul:9000"
        MINIO_ACCESS_KEY = "${MINIO_ACCESS_KEY}"
        MINIO_SECRET_KEY = "${MINIO_SECRET_KEY}"
        CLICKHOUSE_HOST = "clickhouse.service.consul"
        PROJECTS = "aanbestedingen,insolventies,subsidies,jaarstukken"
      }
    }
  }
}
```

### GPU Worker (systemd)

```bash
# Copy systemd service file
sudo cp deploy/docproc-gpu-worker.service /etc/systemd/system/

# Enable and start
sudo systemctl enable docproc-gpu-worker
sudo systemctl start docproc-gpu-worker

# View logs
sudo journalctl -u docproc-gpu-worker -f
```

## Performance Tuning

- **CPU Worker**: Increase replicas for higher throughput
- **GPU Worker**: Adjust batch size based on VRAM
- **ClickHouse**: Tune S3Queue threads based on ingestion rate
- **MinIO**: Use multiple workers polling different projects

## Monitoring

- Worker health: Check docker/systemd status
- Processing rate: Count files in inbox vs done
- ClickHouse ingestion: Query documents table timestamps
- Error rate: Parse worker logs for exceptions
