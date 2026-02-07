# PDF Processing Pipeline - Integration Plan

## Overview

Integrate the subsidie PDF downloader with the ODC document processing pipeline to automatically extract, analyze, and store subsidy data in ClickHouse.

## Architecture

```
┌─────────────────────────┐
│  Subsidie Downloader    │
│  (subsidie-pdf-         │
│   downloader/)          │
└───────────┬─────────────┘
            │ downloads PDFs
            │ + creates metadata
            ▼
┌─────────────────────────┐
│  Processing Queue       │
│  data/queue/            │
│  ├── subsidies/         │
│  │   ├── limburg/       │
│  │   │   ├── doc.pdf    │
│  │   │   └── doc.json   │◄─── Metadata sidecar
│  │   └── drenthe/       │
│  └── jaarstukken/       │
└───────────┬─────────────┘
            │ monitors folder
            ▼
┌─────────────────────────┐
│  PDF Extractor          │
│  (ODC-document-         │
│   processing/)          │
│  - Reads metadata       │
│  - Extracts text/tables │
│  - Runs LLM analysis    │
└───────────┬─────────────┘
            │ writes NDJSON
            ▼
┌─────────────────────────┐
│  Processed Output       │
│  data/processed/        │
│  └── enriched/          │
│      ├── doc.ndjson     │
│      └── doc.json       │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  ClickHouse             │
│  (searchable database)  │
└─────────────────────────┘
```

## Metadata Schema

Each PDF gets a sidecar JSON file with processing instructions and context.

### File Structure

```
data/queue/subsidies/limburg/subsidieregister_2e_kwartaal_2021.pdf
data/queue/subsidies/limburg/subsidieregister_2e_kwartaal_2021.json  ← metadata
```

### Metadata Format

```json
{
  "version": "1.0",
  "document": {
    "source_url": "https://www.limburg.nl/subsidies/...",
    "download_date": "2026-02-07T13:38:00Z",
    "sha256": "abc123...",
    "file_size": 163948,
    "filename": "subsidieregister_2e_kwartaal_2021.pdf"
  },

  "classification": {
    "project": "subsidies",
    "document_type": "subsidieregister",
    "source": "limburg",
    "period": {
      "type": "quarter",
      "year": 2021,
      "quarter": 2,
      "start_date": "2021-04-01",
      "end_date": "2021-06-30"
    }
  },

  "processing": {
    "priority": "normal",
    "tasks": [
      "text_extraction",
      "table_extraction",
      "entity_extraction",
      "llm_subsidy_analysis"
    ],
    "llm_config": {
      "model": "qwen3:8b",
      "analyses": [
        "subsidy_table_analysis",
        "organization_categorization"
      ]
    }
  },

  "expected_output": {
    "table_structure": {
      "expected_columns": [
        "Naam regeling",
        "Datum",
        "Naam organisatie",
        "Naam project",
        "Bedrag",
        "Zaaknummer"
      ],
      "estimated_rows": 100
    }
  },

  "context": {
    "government_level": "provincie",
    "region": "Limburg",
    "language": "nl",
    "themes": [
      "cultuur",
      "economie",
      "innovatie",
      "erfgoed"
    ]
  }
}
```

## Downloader Integration

### Changes to `subsidie-pdf-downloader/`

#### 1. Add Metadata Generation

**File**: `downloaders/base.py`

```python
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

class BaseDownloader:
    def create_metadata(
        self,
        pdf_path: Path,
        source_url: str,
        classification: Dict,
        context: Dict,
        expected_output: Optional[Dict] = None
    ) -> Dict:
        """Generate metadata JSON for a downloaded PDF."""

        # Calculate SHA256
        sha256 = hashlib.sha256()
        with open(pdf_path, 'rb') as f:
            sha256.update(f.read())

        metadata = {
            "version": "1.0",
            "document": {
                "source_url": source_url,
                "download_date": datetime.utcnow().isoformat() + "Z",
                "sha256": sha256.hexdigest(),
                "file_size": pdf_path.stat().st_size,
                "filename": pdf_path.name
            },
            "classification": classification,
            "processing": self.get_processing_config(classification),
            "context": context
        }

        if expected_output:
            metadata["expected_output"] = expected_output

        return metadata

    def get_processing_config(self, classification: Dict) -> Dict:
        """Get processing configuration based on document type."""

        doc_type = classification.get("document_type")

        if doc_type == "subsidieregister":
            return {
                "priority": "normal",
                "tasks": [
                    "text_extraction",
                    "table_extraction",
                    "entity_extraction",
                    "llm_subsidy_analysis"
                ],
                "llm_config": {
                    "model": "qwen3:8b",
                    "analyses": [
                        "subsidy_table_analysis",
                        "organization_categorization"
                    ]
                }
            }

        elif doc_type == "jaarverslag":
            return {
                "priority": "high",
                "tasks": [
                    "text_extraction",
                    "table_extraction",
                    "entity_extraction",
                    "llm_financial_analysis"
                ],
                "llm_config": {
                    "model": "qwen3:8b",
                    "analyses": [
                        "government_funding_detection",
                        "board_member_extraction",
                        "financial_summary"
                    ]
                }
            }

        else:
            # Default processing
            return {
                "priority": "normal",
                "tasks": [
                    "text_extraction",
                    "entity_extraction"
                ]
            }

    def save_with_metadata(
        self,
        pdf_path: Path,
        source_url: str,
        classification: Dict,
        context: Dict,
        expected_output: Optional[Dict] = None
    ):
        """Save PDF and create accompanying metadata JSON."""

        # Generate metadata
        metadata = self.create_metadata(
            pdf_path,
            source_url,
            classification,
            context,
            expected_output
        )

        # Save metadata JSON alongside PDF
        metadata_path = pdf_path.with_suffix('.json')
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        print(f"✓ Saved metadata: {metadata_path.name}")
```

#### 2. Update Limburg Downloader

**File**: `downloaders/limburg.py`

```python
def download_pdf(self, url: str, filename: str) -> bool:
    """Download PDF and create metadata."""

    output_path = self.output_dir / filename

    # Skip if already exists
    if output_path.exists() and self.check_manifest(filename):
        print(f"⊘ Skip: {filename} (already downloaded)")
        return True

    try:
        # Download PDF
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        with open(output_path, 'wb') as f:
            f.write(response.content)

        # Parse period from filename
        period_info = self.parse_period_from_filename(filename)

        # Create metadata
        self.save_with_metadata(
            pdf_path=output_path,
            source_url=url,
            classification={
                "project": "subsidies",
                "document_type": "subsidieregister",
                "source": "limburg",
                "period": period_info
            },
            context={
                "government_level": "provincie",
                "region": "Limburg",
                "language": "nl",
                "themes": [
                    "cultuur",
                    "economie",
                    "innovatie",
                    "erfgoed",
                    "onderwijs"
                ]
            },
            expected_output={
                "table_structure": {
                    "expected_columns": [
                        "Naam regeling",
                        "Datum",
                        "Naam organisatie",
                        "Naam project",
                        "Bedrag",
                        "Zaaknummer"
                    ],
                    "estimated_rows": 100
                }
            }
        )

        # Update manifest
        self.update_manifest(filename, url)

        return True

    except Exception as e:
        print(f"✗ Error downloading {filename}: {e}")
        return False

def parse_period_from_filename(self, filename: str) -> Dict:
    """Extract period information from filename."""

    # Examples:
    # subsidieregister_2e_kwartaal_2021.pdf
    # subsidieregister_3e_kwartaal_2019_rectificatie.pdf

    import re

    # Try to match quarter pattern
    quarter_match = re.search(r'(\d)e_kwartaal_(\d{4})', filename)
    if quarter_match:
        quarter = int(quarter_match.group(1))
        year = int(quarter_match.group(2))

        # Calculate start/end dates
        start_month = (quarter - 1) * 3 + 1
        end_month = quarter * 3

        import calendar
        last_day = calendar.monthrange(year, end_month)[1]

        return {
            "type": "quarter",
            "year": year,
            "quarter": quarter,
            "start_date": f"{year}-{start_month:02d}-01",
            "end_date": f"{year}-{end_month:02d}-{last_day}"
        }

    # Try year pattern
    year_match = re.search(r'(\d{4})', filename)
    if year_match:
        year = int(year_match.group(1))
        return {
            "type": "annual",
            "year": year,
            "start_date": f"{year}-01-01",
            "end_date": f"{year}-12-31"
        }

    return {"type": "unknown"}
```

#### 3. New Directory Structure

```
subsidie-pdf-downloader/
├── data/
│   ├── queue/           ← NEW: Ready for processing
│   │   └── subsidies/
│   │       ├── limburg/
│   │       │   ├── subsidieregister_2e_kwartaal_2021.pdf
│   │       │   ├── subsidieregister_2e_kwartaal_2021.json
│   │       │   └── ...
│   │       ├── drenthe/
│   │       └── friesland/
│   ├── pdf/             ← OLD: Archive of downloaded PDFs
│   └── manifest.json
```

## PDF Extractor Integration

### Changes to `ODC-document-processing/`

#### 1. Metadata-Aware Processing

**File**: `cpu-worker/src/metadata_reader.py` (NEW)

```python
"""Read and validate metadata for PDF processing."""
import json
from pathlib import Path
from typing import Dict, Optional

class MetadataReader:
    """Read metadata JSON files."""

    @staticmethod
    def read_metadata(pdf_path: Path) -> Optional[Dict]:
        """Read metadata JSON for a PDF file."""

        metadata_path = pdf_path.with_suffix('.json')

        if not metadata_path.exists():
            # No metadata, use defaults
            return None

        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)

            # Validate version
            if metadata.get('version') != '1.0':
                print(f"⚠ Warning: Unknown metadata version for {pdf_path.name}")

            return metadata

        except Exception as e:
            print(f"✗ Error reading metadata for {pdf_path.name}: {e}")
            return None

    @staticmethod
    def get_processing_tasks(metadata: Optional[Dict]) -> list:
        """Get list of processing tasks from metadata."""

        if not metadata:
            # Default tasks
            return ["text_extraction", "entity_extraction"]

        return metadata.get("processing", {}).get("tasks", [])

    @staticmethod
    def get_llm_config(metadata: Optional[Dict]) -> Dict:
        """Get LLM configuration from metadata."""

        if not metadata:
            return {"model": "qwen3:8b", "analyses": []}

        return metadata.get("processing", {}).get("llm_config", {
            "model": "qwen3:8b",
            "analyses": []
        })

    @staticmethod
    def get_document_context(metadata: Optional[Dict]) -> Dict:
        """Get document context from metadata."""

        if not metadata:
            return {}

        context = {
            **metadata.get("classification", {}),
            **metadata.get("context", {})
        }

        return context
```

#### 2. Enhanced Main Processor

**File**: `cpu-worker/src/main.py`

```python
from pathlib import Path
from metadata_reader import MetadataReader
from extract import extract_text_pymupdf
from tables import extract_tables
from entities import extract_entities
from subsidie_analyzer import analyze_subsidy_table, detect_government_funding

def process_document(pdf_path: Path):
    """Process a single PDF with metadata-driven configuration."""

    print(f"\n{'='*60}")
    print(f"Processing: {pdf_path.name}")
    print(f"{'='*60}")

    # Read metadata
    metadata = MetadataReader.read_metadata(pdf_path)
    tasks = MetadataReader.get_processing_tasks(metadata)
    llm_config = MetadataReader.get_llm_config(metadata)
    context = MetadataReader.get_document_context(metadata)

    print(f"Tasks: {', '.join(tasks)}")
    print(f"LLM: {llm_config.get('model')} - {llm_config.get('analyses')}")

    result = {
        "document_id": pdf_path.stem,
        "source_file": pdf_path.name,
        "metadata": metadata,
        "extractions": {}
    }

    # 1. Text extraction
    if "text_extraction" in tasks:
        print("\n[1/4] Extracting text...")
        text = extract_text_pymupdf(str(pdf_path))
        result["extractions"]["text"] = {
            "length": len(text),
            "content": text[:5000]  # Preview
        }
        print(f"✓ Extracted {len(text):,} characters")

    # 2. Table extraction
    if "table_extraction" in tasks:
        print("\n[2/4] Extracting tables...")
        tables = extract_tables(str(pdf_path))
        result["extractions"]["tables"] = {
            "count": len(tables),
            "data": tables
        }
        print(f"✓ Extracted {len(tables)} tables")

    # 3. Entity extraction
    if "entity_extraction" in tasks:
        print("\n[3/4] Extracting entities...")
        entities = extract_entities(text)
        result["extractions"]["entities"] = entities
        print(f"✓ Found {len(entities)} entities")

    # 4. LLM analysis
    if "llm_subsidy_analysis" in tasks:
        print("\n[4/4] Running LLM subsidy analysis...")

        if tables:
            analysis = analyze_subsidy_table(
                tables[0],
                text[:500],
                model=llm_config.get("model", "qwen3:8b")
            )
            result["extractions"]["llm_subsidy_analysis"] = analysis

            if analysis:
                print(f"✓ Analyzed {analysis.get('aantal_rijen', 0)} subsidy rows")

    if "llm_financial_analysis" in tasks:
        print("\n[4/4] Running LLM financial analysis...")

        funding = detect_government_funding(
            text,
            tables,
            model=llm_config.get("model", "qwen3:8b")
        )
        result["extractions"]["llm_government_funding"] = funding

        if funding:
            total = funding.get("overheidsfinanciering", {}).get("totaal_2024")
            print(f"✓ Detected government funding: {total}")

    return result

def main():
    """Main processing loop."""

    import sys

    # Queue directory
    queue_dir = Path("../../subsidie-pdf-downloader/data/queue")

    if not queue_dir.exists():
        print(f"✗ Queue directory not found: {queue_dir}")
        sys.exit(1)

    # Find all PDFs with metadata
    pdf_files = list(queue_dir.rglob("*.pdf"))

    print(f"Found {len(pdf_files)} PDFs to process")

    for pdf_path in pdf_files:
        try:
            result = process_document(pdf_path)

            # Save output
            output_dir = Path("../data/processed/enriched")
            output_dir.mkdir(parents=True, exist_ok=True)

            output_path = output_dir / f"{pdf_path.stem}.json"

            import json
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

            print(f"\n✓ Saved: {output_path.name}")

        except Exception as e:
            print(f"\n✗ Failed to process {pdf_path.name}: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    main()
```

## Workflow

### 1. Download Phase

```bash
cd /home/erik/Code/subsidie-pdf-downloader

# Download all PDFs (creates PDFs + metadata JSONs)
python download_all.py

# Output:
# data/queue/subsidies/limburg/subsidieregister_2e_kwartaal_2021.pdf
# data/queue/subsidies/limburg/subsidieregister_2e_kwartaal_2021.json
# ...
```

### 2. Processing Phase

```bash
cd /home/erik/Code/ODC-document-processing/cpu-worker

# Process all PDFs in queue
python -m src.main

# Reads metadata, runs configured tasks, saves enriched output
```

### 3. Output

```
ODC-document-processing/data/processed/enriched/
├── subsidieregister_2e_kwartaal_2021.json
├── subsidieregister_3e_kwartaal_2021.json
└── ...
```

Each output JSON contains:
- Original metadata
- Extracted text (preview)
- Tables
- Entities
- LLM analysis results

## Advantages of This Approach

✅ **Flexible**: Different processing for different document types
✅ **Traceable**: Full metadata chain from download to extraction
✅ **Resumable**: Can reprocess with different settings
✅ **Scalable**: Easy to add new document types
✅ **Testable**: Clear input/output contracts
✅ **Self-documenting**: Metadata explains what each document is

## Implementation Checklist

### Phase 1: Metadata Foundation
- [ ] Create `BaseDownloader.create_metadata()`
- [ ] Create `BaseDownloader.save_with_metadata()`
- [ ] Update `limburg.py` to generate metadata
- [ ] Update other downloaders (drenthe, friesland, tilburg)
- [ ] Test metadata generation

### Phase 2: Queue Structure
- [ ] Create `data/queue/` directory structure
- [ ] Modify downloaders to save to `queue/` instead of `pdf/`
- [ ] Keep `pdf/` as archive or migrate old files

### Phase 3: Extractor Integration
- [ ] Create `metadata_reader.py`
- [ ] Update `main.py` to read metadata
- [ ] Implement metadata-driven task selection
- [ ] Test with sample PDFs

### Phase 4: End-to-End Test
- [ ] Download 1-2 PDFs with metadata
- [ ] Process them with extractor
- [ ] Verify output quality
- [ ] Validate metadata chain

### Phase 5: Batch Processing
- [ ] Process all 71 PDFs
- [ ] Monitor for errors
- [ ] Validate extraction quality
- [ ] Prepare for ClickHouse ingestion

## Next Steps

1. **Create metadata schema** (done above)
2. **Implement in downloader** (base classes)
3. **Test with 1 PDF** (Limburg Q2 2021)
4. **Verify extractor reads metadata correctly**
5. **Run full batch** (all 71 PDFs)

Would you like me to start implementing Phase 1?
