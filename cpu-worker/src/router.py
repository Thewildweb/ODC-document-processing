"""Smart section detection for LLM processing."""
import re
import logging
from typing import List

from .models import SectionForLLM

logger = logging.getLogger(__name__)


# Section patterns for different document types
SECTION_PATTERNS = {
    'award_criteria': [
        r'gunningscriteria',
        r'evaluatiecriteria',
        r'beoordelingscriteria',
        r'selectiecriteria',
        r'uitsluitingsgronden',
    ],
    'requirements': [
        r'programma van eisen',
        r'functionele eisen',
        r'technische specificaties',
        r'technische eisen',
        r'kwaliteitseisen',
    ],
    'summary': [
        r'samenvatting',
        r'projectomschrijving',
        r'opdrachtomschrijving',
        r'doel van de opdracht',
    ],
    'financial': [
        r'raming',
        r'budget',
        r'kostenbegroting',
        r'geraamde waarde',
    ],
    'timeline': [
        r'planning',
        r'tijdpad',
        r'termijn',
        r'looptijd',
        r'deadline',
    ],
}


def _find_section(text: str, patterns: List[str]) -> List[tuple]:
    """
    Find sections matching given patterns.

    Returns list of (start_pos, end_pos) tuples for matching sections.
    """
    matches = []
    text_lower = text.lower()

    for pattern in patterns:
        # Find all occurrences
        for match in re.finditer(pattern, text_lower):
            # Extract section: from pattern match to next section header or 1000 chars
            start = match.start()

            # Look for next section header (lines starting with #, numbered lists, etc.)
            next_section_pattern = r'\n(?:#{1,3}\s|[0-9]+\.(?:[0-9]+\.?)?\s|\n\n)'
            next_section = re.search(next_section_pattern, text[start + 100:])

            if next_section:
                end = start + 100 + next_section.start()
            else:
                end = min(start + 2000, len(text))  # Default: 2000 chars

            matches.append((start, end))

    # Merge overlapping sections
    if not matches:
        return []

    matches.sort()
    merged = [matches[0]]

    for start, end in matches[1:]:
        last_start, last_end = merged[-1]

        if start <= last_end:
            # Overlapping: merge
            merged[-1] = (last_start, max(last_end, end))
        else:
            merged.append((start, end))

    return merged


def detect_sections(text: str, project: str = None) -> List[SectionForLLM]:
    """
    Detect sections worth sending to LLM for structured extraction.

    Args:
        text: Document text
        project: Project name (can be used for project-specific patterns)

    Returns:
        List of sections flagged for LLM processing
    """
    sections = []

    for section_type, patterns in SECTION_PATTERNS.items():
        matches = _find_section(text, patterns)

        for start, end in matches:
            section_text = text[start:end].strip()

            # Only include if section has meaningful content
            if len(section_text) > 100:
                sections.append(SectionForLLM(
                    section_type=section_type,
                    text=section_text,
                    start_char=start,
                    end_char=end
                ))

    logger.info(f"Detected {len(sections)} sections for LLM processing")

    # Log section types found
    section_counts = {}
    for section in sections:
        section_counts[section.section_type] = section_counts.get(section.section_type, 0) + 1

    for section_type, count in section_counts.items():
        logger.info(f"  - {section_type}: {count} sections")

    return sections
