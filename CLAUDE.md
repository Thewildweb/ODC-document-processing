# ODC Document Processing Service

This service provides centralized PDF processing for ODC projects: text extraction, NER, table extraction, and vectorization.

## Architecture

- **CPU Worker**: Text extraction, table extraction, NER (spaCy)
- **GPU Worker**: Embeddings (E5-NL), small LLM inference (14B)
- **Storage**: MinIO for documents, ClickHouse for structured data

## MinIO Folder Structure

```
documents/{project}/inbox/     - New PDFs to process
documents/{project}/done/      - Processed PDFs (archived)
documents/{project}/processed/ - CPU worker output (JSON + MD)
documents/{project}/enriched/  - GPU worker output (NDJSON)
```

## Processing Pipeline

1. Projects upload PDFs to `documents/{project}/inbox/`
2. CPU worker extracts text, tables, entities → writes to `processed/`
3. GPU worker generates embeddings, runs LLM → writes to `enriched/`
4. ClickHouse auto-ingests from `enriched/` via S3Queue

## Development

```bash
# CPU worker (local dev)
cd cpu-worker
docker-compose up

# GPU worker (local dev)
cd gpu-worker
docker-compose up
```

## Configuration

Environment variables:
- `MINIO_ENDPOINT`: MinIO server URL
- `MINIO_ACCESS_KEY`: MinIO access key
- `MINIO_SECRET_KEY`: MinIO secret key
- `CLICKHOUSE_HOST`: ClickHouse server URL
- `PROJECTS`: Comma-separated list of projects to watch (default: all)

## Code Guidelines

- Use `odc-lib` for MinIO/ClickHouse connections
- Process PDFs incrementally (don't accumulate in memory)
- Track processing state to support resume on failure
- Write results as NDJSON for ClickHouse ingestion
- Use structured logging (JSON format)
