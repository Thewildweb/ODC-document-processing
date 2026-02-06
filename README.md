# ODC Document Processing Service

Centralized document processing pipeline for ODC projects. Processes PDFs uploaded to MinIO and extracts:

- **Text content** (markdown format via pymupdf4llm + Docling fallback)
- **Tables** (pdfplumber + Docling)
- **Named entities** (spaCy + custom regex matchers)
- **Embeddings** (E5-NL model on GPU)
- **LLM extractions** (14B model for specific sections)

Results are stored in ClickHouse for downstream consumption by ODC projects.

## Quick Start

```bash
# Start CPU worker (local dev)
cd cpu-worker
docker-compose up

# Start GPU worker (requires NVIDIA GPU)
cd gpu-worker
docker-compose up
```

## Architecture

```
Projects → MinIO inbox → CPU Worker → MinIO processed → GPU Worker → ClickHouse
```

See [CLAUDE.md](CLAUDE.md) for detailed architecture and development guidelines.

## Supported Projects

- `aanbestedingen` - Public procurement documents
- `insolventies` - Insolvency documents
- `subsidies` - Subsidy documents
- `jaarstukken` - Annual reports

## License

MIT
