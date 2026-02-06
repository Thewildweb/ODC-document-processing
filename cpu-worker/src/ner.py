"""Named Entity Recognition for Dutch documents."""
import re
import logging
from typing import List
import spacy

from .models import Entity

logger = logging.getLogger(__name__)

# Load spaCy model (done once at module import)
try:
    nlp = spacy.load('nl_core_news_lg')
    logger.info("Loaded spaCy model: nl_core_news_lg")
except OSError:
    logger.error("spaCy model nl_core_news_lg not found. Run: python -m spacy download nl_core_news_lg")
    nlp = None


# Regex patterns for structured identifiers
PATTERNS = {
    'IBAN': re.compile(r'\bNL\d{2}[A-Z]{4}\d{10}\b'),
    'KVK': re.compile(r'\b\d{8}\b'),  # 8-digit number, needs context check
    'BSN': re.compile(r'\b\d{8,9}\b'),  # 8 or 9 digits, needs 11-check validation
    'CPV': re.compile(r'\b\d{8}-\d\b'),  # CPV code: 12345678-9
}

# Context keywords for KvK detection
KVK_CONTEXT = ['kvk', 'kamer van koophandel', 'handelsregister']


def _validate_bsn_11check(bsn: str) -> bool:
    """
    Validate BSN using 11-check.

    The 11-check validates Dutch BSN (Burgerservicenummer) numbers.
    Formula: (9×n1 + 8×n2 + 7×n3 + ... + 2×n8 + -1×n9) mod 11 = 0
    """
    if len(bsn) not in (8, 9):
        return False

    # Pad to 9 digits if needed
    bsn = bsn.zfill(9)

    try:
        digits = [int(d) for d in bsn]
        check_sum = sum((9 - i) * d for i, d in enumerate(digits[:-1]))
        check_sum += -1 * digits[-1]
        return check_sum % 11 == 0
    except (ValueError, IndexError):
        return False


def _extract_regex_entities(text: str) -> List[Entity]:
    """Extract structured identifiers using regex patterns."""
    entities = []

    # IBAN
    for match in PATTERNS['IBAN'].finditer(text):
        entities.append(Entity(
            type='IBAN',
            value=match.group(),
            normalized=match.group().replace(' ', ''),
            start_char=match.start(),
            end_char=match.end(),
            confidence=1.0
        ))

    # KvK (needs context verification)
    for match in PATTERNS['KVK'].finditer(text):
        # Check surrounding context
        context_start = max(0, match.start() - 50)
        context_end = min(len(text), match.end() + 50)
        context = text[context_start:context_end].lower()

        if any(keyword in context for keyword in KVK_CONTEXT):
            entities.append(Entity(
                type='KVK',
                value=match.group(),
                normalized=match.group(),
                start_char=match.start(),
                end_char=match.end(),
                confidence=0.9
            ))

    # BSN (needs 11-check validation)
    for match in PATTERNS['BSN'].finditer(text):
        bsn = match.group()
        if _validate_bsn_11check(bsn):
            entities.append(Entity(
                type='BSN',
                value=bsn,
                normalized=bsn.zfill(9),
                start_char=match.start(),
                end_char=match.end(),
                confidence=0.85  # Lower confidence as BSN is sensitive
            ))

    # CPV codes
    for match in PATTERNS['CPV'].finditer(text):
        entities.append(Entity(
            type='CPV',
            value=match.group(),
            normalized=match.group(),
            start_char=match.start(),
            end_char=match.end(),
            confidence=1.0
        ))

    return entities


def _extract_spacy_entities(text: str) -> List[Entity]:
    """Extract entities using spaCy NER."""
    if nlp is None:
        logger.warning("spaCy model not loaded, skipping NER")
        return []

    entities = []

    # Process text in chunks to avoid memory issues
    chunk_size = 1000000  # 1M chars
    for i in range(0, len(text), chunk_size):
        chunk = text[i:i + chunk_size]
        doc = nlp(chunk)

        for ent in doc.ents:
            # Map spaCy labels to our types
            entity_type = ent.label_

            # Filter for relevant types
            if entity_type in ('PER', 'ORG', 'LOC', 'DATE', 'MONEY', 'PERCENT', 'GPE'):
                entities.append(Entity(
                    type=entity_type,
                    value=ent.text,
                    normalized=ent.text.strip(),
                    start_char=i + ent.start_char,
                    end_char=i + ent.end_char,
                    confidence=0.8  # spaCy doesn't provide confidence scores
                ))

    return entities


def extract_entities(text: str) -> List[Entity]:
    """
    Extract named entities from text using hybrid approach.

    Combines:
    1. spaCy for general entities (ORG, PER, LOC, DATE, MONEY)
    2. Regex matchers for structured identifiers (IBAN, KvK, BSN, CPV)

    Args:
        text: Document text

    Returns:
        List of extracted entities
    """
    entities = []

    # Extract using spaCy
    spacy_entities = _extract_spacy_entities(text)
    entities.extend(spacy_entities)
    logger.info(f"Extracted {len(spacy_entities)} entities using spaCy")

    # Extract using regex
    regex_entities = _extract_regex_entities(text)
    entities.extend(regex_entities)
    logger.info(f"Extracted {len(regex_entities)} entities using regex")

    # Sort by start position
    entities.sort(key=lambda e: e.start_char)

    return entities
