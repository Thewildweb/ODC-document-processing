"""Subsidy-specific table analysis using LLM."""
import json
import logging
import subprocess
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


def analyze_subsidy_table(table_data: str, context: str, model: str = "qwen3:8b") -> Optional[Dict]:
    """
    Analyze a subsidy table using LLM to extract structured data.

    Args:
        table_data: Extracted table as text
        context: Surrounding text for context
        model: Ollama model to use

    Returns:
        Structured dict with extracted subsidy data
    """
    prompt = f"""Je bent een expert in het analyseren van Nederlandse subsidieregisters.

Analyseer deze tabel en extraheer:
1. Welke kolommen zijn aanwezig (ontvanger, bedrag, regeling, etc.)
2. Belangrijke subsidies (bedragen > €50.000)
3. Type organisaties (stichtingen, verenigingen, bedrijven, natuurlijke personen)
4. Overheidsniveau (gemeente, provincie, rijk)

Context:
{context[:500]}

Tabel:
{table_data[:2000]}

Geef antwoord als JSON:
{{
  "kolommen": ["ontvanger", "bedrag", "regeling"],
  "aantal_rijen": 25,
  "grote_subsidies": [
    {{"ontvanger": "naam", "bedrag": "€X", "regeling": "naam"}}
  ],
  "organisatie_types": {{
    "stichtingen": 15,
    "bedrijven": 5,
    "natuurlijke_personen": 3
  }},
  "overheidsniveau": "provincie/gemeente",
  "totaal_bedrag_geschat": "€X"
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

            logger.info(f"Analyzed subsidy table: {data.get('aantal_rijen', 0)} rows")
            return data

    except Exception as e:
        logger.error(f"Failed to analyze subsidy table: {e}")
        return None


def detect_government_funding(text: str, tables: List[str], model: str = "qwen3:8b") -> Optional[Dict]:
    """
    Detect government funding in financial statements.

    Args:
        text: Document text
        tables: List of extracted tables as text
        model: Ollama model to use

    Returns:
        Dict with government funding analysis
    """
    # Find the income/baten table
    baten_table = None
    for table in tables:
        if 'baten' in table.lower() or 'inkomsten' in table.lower():
            baten_table = table
            break

    if not baten_table:
        return None

    prompt = f"""Analyseer deze inkomstentabel en identificeer overheidsfinanciering.

Zoek naar:
- Subsidies van overheden (rijk, provincie, gemeente)
- Loterijorganisaties (Nationale Postcode Loterij, etc.)
- EU-subsidies

Tabel:
{baten_table[:2000]}

Context:
{text[:1000]}

Geef JSON:
{{
  "overheidsfinanciering": {{
    "aanwezig": true/false,
    "bronnen": [
      {{"type": "directe subsidies", "bedrag_2024": "€X", "bedrag_2023": "€Y"}},
      {{"type": "loterijorganisaties", "bedrag_2024": "€X", "bedrag_2023": "€Y"}}
    ],
    "totaal_2024": "€X",
    "percentage_van_totaal": "X%"
  }},
  "totale_baten_2024": "€X"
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

        # Extract JSON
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

            logger.info(f"Government funding analysis: {data.get('overheidsfinanciering', {}).get('aanwezig')}")
            return data

    except Exception as e:
        logger.error(f"Failed to detect government funding: {e}")
        return None
