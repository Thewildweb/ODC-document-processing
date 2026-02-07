# Adding New Document Types - Guide

This guide shows you how to extend the PDF processing system to handle new types of documents.

---

## Quick Overview

To add a new document type, you need to:

1. **Define what to extract** (columns, data, analysis needed)
2. **Create metadata template** (tells the processor what to do)
3. **Add custom analyzer** (optional, if LLM analysis is needed)
4. **Generate metadata** in downloader
5. **Test with sample document**

---

## Example: Adding "Aanbestedingen" (Procurement Documents)

Let's walk through adding support for procurement documents as an example.

### Step 1: Define What You Want to Extract

First, understand your document structure:

**Aanbestedingen typically contain**:
- Tender title and description
- CPV codes (procurement classification)
- Contracting authority
- Contract amounts (min/max budget)
- Deadlines (submission, award)
- Award criteria
- Winning bidder (if awarded)
- Contract duration

### Step 2: Create Metadata Template

Create a metadata JSON that describes this document type:

**File**: `metadata-templates/aanbesteding-template.json`

```json
{
  "version": "1.0",
  "classification": {
    "project": "aanbestedingen",
    "document_type": "aanbesteding_publicatie",
    "source": "tenderned"
  },

  "processing": {
    "priority": "normal",
    "tasks": [
      "text_extraction",
      "table_extraction",
      "entity_extraction",
      "llm_procurement_analysis"
    ],
    "llm_config": {
      "model": "qwen3:8b",
      "analyses": [
        "extract_procurement_details",
        "extract_cpv_codes",
        "extract_budget_amounts",
        "extract_deadlines"
      ]
    }
  },

  "expected_output": {
    "fields": [
      "tender_title",
      "contracting_authority",
      "cpv_codes",
      "budget_min",
      "budget_max",
      "submission_deadline",
      "award_criteria",
      "contract_duration"
    ]
  },

  "context": {
    "government_level": "varies",
    "language": "nl",
    "sector": "public_procurement"
  }
}
```

### Step 3: Add Custom LLM Analyzer (Optional)

If you need custom LLM analysis, create a new analyzer function.

**File**: `cpu-worker/src/procurement_analyzer.py` (NEW)

```python
"""Procurement-specific document analysis using LLM."""
import json
import logging
import subprocess
from typing import Dict, Optional

logger = logging.getLogger(__name__)


def extract_procurement_details(
    text: str,
    tables: list,
    model: str = "qwen3:8b"
) -> Optional[Dict]:
    """
    Extract structured procurement data from tender documents.

    Args:
        text: Full document text
        tables: Extracted tables
        model: Ollama model to use

    Returns:
        Structured dict with procurement details
    """

    prompt = f"""Je bent een expert in het analyseren van Nederlandse aanbestedingsdocumenten.

Analyseer dit document en extraheer:

1. **Titel van de aanbesteding**
2. **Aanbestedende dienst** (naam organisatie)
3. **CPV-codes** (procurement classification codes)
4. **Budget** (minimum en maximum bedragen)
5. **Inschrijvingsdatum** (deadline voor indiening)
6. **Gunningscriteria** (prijs, kwaliteit, etc.)
7. **Looptijd contract**

Document tekst (eerste 3000 tekens):
{text[:3000]}

Geef antwoord als JSON:
{{
  "titel": "...",
  "aanbestedende_dienst": "...",
  "cpv_codes": ["12345678", "87654321"],
  "budget": {{
    "minimum": "€X",
    "maximum": "€Y",
    "geschat": "€Z"
  }},
  "deadlines": {{
    "inschrijving": "YYYY-MM-DD",
    "gunning_verwacht": "YYYY-MM-DD"
  }},
  "gunningscriteria": [
    {{"type": "prijs", "weging": "40%"}},
    {{"type": "kwaliteit", "weging": "60%"}}
  ],
  "looptijd": {{
    "jaren": 2,
    "verlengbaar": true
  }},
  "sector": "...",
  "type_procedure": "openbaar/niet-openbaar"
}}

Denk na, geef JSON.
"""

    try:
        result = subprocess.run(
            ['ollama', 'run', model],
            input=prompt.encode('utf-8'),
            capture_output=True,
            timeout=60
        )

        response = result.stdout.decode('utf-8')

        # Extract JSON from response
        start = response.rfind('{')
        if start != -1:
            json_str = response[start:]
            brace_count = 0
            end_pos = 0
            for i, char in enumerate(json_str):
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_pos = i + 1
                        break

            json_str = json_str[:end_pos]
            data = json.loads(json_str)

            logger.info(f"Extracted procurement details: {data.get('titel', 'unknown')}")
            return data

    except Exception as e:
        logger.error(f"Failed to analyze procurement document: {e}")
        return None


def extract_cpv_codes(text: str) -> list:
    """
    Extract CPV codes from text using regex.

    CPV format: 8 digits, sometimes with dash separators
    Example: 45000000 (Construction work)
    """
    import re

    # CPV codes are 8 digits
    pattern = r'\b(\d{8})\b'
    cpv_codes = re.findall(pattern, text)

    # Deduplicate
    return list(set(cpv_codes))


def extract_budget_amounts(text: str) -> Dict:
    """
    Extract budget/contract amounts from procurement text.

    Looks for phrases like:
    - "geraamde waarde"
    - "contractwaarde"
    - "budget"
    """
    import re

    # Find amounts with context
    patterns = {
        'geraamde_waarde': r'geraamde waarde[:\s]+€\s*[\d.,]+',
        'minimum': r'minimum[:\s]+€\s*[\d.,]+',
        'maximum': r'maximum[:\s]+€\s*[\d.,]+',
        'contractwaarde': r'contractwaarde[:\s]+€\s*[\d.,]+',
    }

    amounts = {}
    for key, pattern in patterns.items():
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            # Extract just the amount
            amount_match = re.search(r'€\s*([\d.,]+)', matches[0])
            if amount_match:
                amounts[key] = f"€{amount_match.group(1)}"

    return amounts
```

### Step 4: Update Main Processor

Add support for the new task type in the main processor.

**File**: `cpu-worker/src/main.py` (MODIFY)

```python
# Add import at top
from procurement_analyzer import extract_procurement_details

# In process_document(), add new task handler:

def process_document(pdf_path: Path):
    """Process a single PDF with metadata-driven configuration."""

    # ... existing code ...

    # Add this section for procurement analysis:
    if "llm_procurement_analysis" in tasks:
        print("\n[4/4] Running LLM procurement analysis...")

        procurement_data = extract_procurement_details(
            text=text,
            tables=tables,
            model=llm_config.get("model", "qwen3:8b")
        )

        result["extractions"]["llm_procurement_analysis"] = procurement_data

        if procurement_data:
            print(f"✓ Extracted: {procurement_data.get('titel', 'unknown')}")
            print(f"  Budget: {procurement_data.get('budget', {}).get('geschat', 'unknown')}")
            print(f"  CPV codes: {len(procurement_data.get('cpv_codes', []))}")

    return result
```

### Step 5: Update Downloader to Generate Metadata

In your downloader (or manually), generate metadata for each PDF.

**Example**: Manual metadata for a single file

```python
import json
import hashlib
from pathlib import Path
from datetime import datetime

def create_aanbesteding_metadata(pdf_path: Path, source_url: str):
    """Generate metadata for an aanbesteding PDF."""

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
        "classification": {
            "project": "aanbestedingen",
            "document_type": "aanbesteding_publicatie",
            "source": "tenderned",
            "publication_date": "2026-01-15"  # Extract from PDF if possible
        },
        "processing": {
            "priority": "normal",
            "tasks": [
                "text_extraction",
                "table_extraction",
                "entity_extraction",
                "llm_procurement_analysis"
            ],
            "llm_config": {
                "model": "qwen3:8b",
                "analyses": [
                    "extract_procurement_details",
                    "extract_cpv_codes",
                    "extract_budget_amounts"
                ]
            }
        },
        "context": {
            "government_level": "gemeente",  # or "provincie", "rijk"
            "language": "nl",
            "sector": "public_procurement"
        }
    }

    # Save metadata alongside PDF
    metadata_path = pdf_path.with_suffix('.json')
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    print(f"✓ Created metadata: {metadata_path}")

# Usage:
pdf_path = Path("aanbesteding_12345.pdf")
source_url = "https://www.tenderned.nl/..."
create_aanbesteding_metadata(pdf_path, source_url)
```

### Step 6: Test with Sample Document

```bash
# 1. Place PDF and metadata in queue
cp aanbesteding_12345.pdf data/queue/aanbestedingen/
cp aanbesteding_12345.json data/queue/aanbestedingen/

# 2. Process it
cd cpu-worker
python -m src.main

# 3. Check output
cat ../data/processed/enriched/aanbesteding_12345.json
```

---

## Different Approaches Based on Complexity

### Approach 1: Simple (No Custom Code)

**Use existing analyzers, just configure metadata differently**

Good for: Documents similar to what's already supported

```json
{
  "classification": {
    "project": "my_new_project",
    "document_type": "my_document_type"
  },
  "processing": {
    "tasks": [
      "text_extraction",
      "table_extraction",
      "entity_extraction"
    ]
  }
}
```

**No code changes needed!** Just create metadata, processor handles the rest.

---

### Approach 2: Medium (Add LLM Prompt Only)

**Reuse analyzer infrastructure, write new prompts**

Good for: Documents that need custom interpretation but similar structure

Create new function in existing analyzer file:

```python
# In subsidie_analyzer.py (or create new file)

def analyze_my_document_type(text: str, tables: list, model: str = "qwen3:8b"):
    """Custom analysis for my document type."""

    prompt = f"""
    Analyze this document and extract:
    1. Key field A
    2. Key field B
    3. Key field C

    Document:
    {text[:2000]}

    Return JSON with structure:
    {{
      "field_a": "...",
      "field_b": "...",
      "field_c": "..."
    }}
    """

    # ... rest is same as other analyzers
```

---

### Approach 3: Advanced (Custom Analyzer + Entity Types)

**Full custom processing pipeline**

Good for: Completely new document types with unique requirements

1. Create new analyzer module
2. Add custom regex patterns for entity extraction
3. Define custom output schema
4. Update ClickHouse schema for new fields

---

## Common Document Types - Quick Setup

### Jaarstukken (Annual Reports)

```json
{
  "classification": {
    "project": "jaarstukken",
    "document_type": "jaarverslag"
  },
  "processing": {
    "tasks": ["text_extraction", "table_extraction", "llm_financial_analysis"],
    "llm_config": {
      "model": "qwen3:8b",
      "analyses": ["government_funding_detection", "board_member_extraction"]
    }
  }
}
```

### Insolventies (Bankruptcy Documents)

```json
{
  "classification": {
    "project": "insolventies",
    "document_type": "faillissementsverslag"
  },
  "processing": {
    "tasks": ["text_extraction", "table_extraction", "entity_extraction"],
    "llm_config": {
      "model": "qwen3:8b",
      "analyses": ["extract_debts", "extract_creditors", "extract_timeline"]
    }
  }
}
```

### Raadsbesluiten (Council Decisions)

```json
{
  "classification": {
    "project": "raadsbesluiten",
    "document_type": "raadsbesluit"
  },
  "processing": {
    "tasks": ["text_extraction", "entity_extraction"],
    "llm_config": {
      "model": "qwen3:8b",
      "analyses": ["extract_decision_summary", "extract_voting_results"]
    }
  }
}
```

---

## Quick Recipe: Add New Document Type in 5 Minutes

### 1. Create Metadata File (1 min)

```bash
cat > my_document.json << 'EOF'
{
  "version": "1.0",
  "classification": {
    "project": "my_project",
    "document_type": "my_type",
    "source": "my_source"
  },
  "processing": {
    "tasks": ["text_extraction", "table_extraction"]
  },
  "context": {
    "language": "nl"
  }
}
EOF
```

### 2. Place PDF + Metadata in Queue (30 sec)

```bash
cp my_document.pdf data/queue/my_project/
cp my_document.json data/queue/my_project/
```

### 3. Process It (30 sec)

```bash
cd cpu-worker
python -m src.main
```

### 4. Check Output (30 sec)

```bash
cat ../data/processed/enriched/my_document.json
```

### 5. Iterate (2 min)

- Need more analysis? Add `llm_config` to metadata
- Need custom extraction? Write custom analyzer
- Need specific entities? Add to `entities.py`

---

## Processing Task Reference

### Available Tasks

| Task | What It Does | Output |
|------|-------------|--------|
| `text_extraction` | Extract all text from PDF | Markdown-formatted text |
| `table_extraction` | Extract tables | List of table strings |
| `entity_extraction` | Find IBANs, KvK, amounts, dates | Dict of entity types |
| `llm_subsidy_analysis` | Analyze subsidy tables | Structured subsidy data |
| `llm_financial_analysis` | Detect gov funding in jaarstukken | Financial breakdown |
| `llm_procurement_analysis` | Extract procurement details (example) | Tender details |

### Add Your Own Task

**In metadata**:
```json
{
  "processing": {
    "tasks": ["text_extraction", "my_custom_task"]
  }
}
```

**In main.py**:
```python
if "my_custom_task" in tasks:
    print("\nRunning my custom task...")
    result = my_custom_function(text, tables)
    output["extractions"]["my_custom_task"] = result
```

---

## LLM Analysis Configuration

### Model Selection

```json
{
  "llm_config": {
    "model": "qwen3:8b",        // Recommended (reasoning, 12GB VRAM)
    // "model": "qwen2.5:7b",   // Faster, less accurate
    // "model": "qwen3:14b",    // More accurate, 24GB VRAM needed
    // "model": "llama3.1:8b",  // Alternative
  }
}
```

### Custom Analyses

```json
{
  "llm_config": {
    "model": "qwen3:8b",
    "analyses": [
      "extract_summary",           // Your custom analysis functions
      "classify_sentiment",
      "extract_key_dates",
      "identify_stakeholders"
    ],
    "temperature": 0.1,            // Optional: control randomness
    "max_tokens": 2000             // Optional: limit response length
  }
}
```

---

## Troubleshooting

### My document isn't being processed

**Check**:
1. Is metadata JSON valid? (`python -m json.tool metadata.json`)
2. Is metadata filename same as PDF? (`doc.pdf` → `doc.json`)
3. Are both files in queue directory?
4. Are tasks spelled correctly in metadata?

### Extraction quality is poor

**Try**:
1. Check if PDF is text-based (not scanned image)
2. Try docling fallback for complex layouts
3. Adjust LLM prompt for your specific document structure
4. Provide more context in metadata

### LLM analysis returns nothing

**Check**:
1. Is Ollama running? (`ollama list`)
2. Is model downloaded? (`ollama pull qwen3:8b`)
3. Check timeout (increase in analyzer code)
4. Verify prompt is clear and specific

---

## Best Practices

### 1. Start Simple
- Begin with just `text_extraction`
- Add more tasks incrementally
- Test each addition

### 2. Use Descriptive Metadata
- Clear project names
- Specific document types
- Rich context information

### 3. Validate Output
- Check sample extractions manually
- Compare LLM analysis to actual document
- Iterate on prompts if needed

### 4. Document Your Additions
- Note what each custom analyzer does
- Keep example metadata templates
- Document expected input/output structure

---

## Summary

**To add a new document type:**

1. **Minimal** (no code): Just create metadata with standard tasks
2. **Custom LLM** (some code): Write new analyzer function, update main.py
3. **Full custom** (more code): New analyzer module + entity types + schema

**Most common**: Option 1 or 2 gets you 90% of the way there!

The system is designed to be **extended through metadata** rather than code changes, making it easy to support new document types without touching the core pipeline.
