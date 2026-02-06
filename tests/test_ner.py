"""Tests for Named Entity Recognition."""
import pytest


def test_iban_extraction():
    """Test IBAN extraction."""
    from cpu_worker.src.ner import extract_entities

    text = "Betaal naar IBAN: NL02ABNA0123456789 voor levering."

    entities = extract_entities(text)

    iban_entities = [e for e in entities if e.type == 'IBAN']
    assert len(iban_entities) == 1
    assert iban_entities[0].value == 'NL02ABNA0123456789'
    assert iban_entities[0].confidence == 1.0


def test_kvk_extraction():
    """Test KvK number extraction with context."""
    from cpu_worker.src.ner import extract_entities

    text = "Het bedrijf is geregistreerd bij de KvK onder nummer 12345678."

    entities = extract_entities(text)

    kvk_entities = [e for e in entities if e.type == 'KVK']
    assert len(kvk_entities) == 1
    assert kvk_entities[0].value == '12345678'


def test_kvk_without_context():
    """Test that 8-digit numbers without KvK context are not extracted."""
    from cpu_worker.src.ner import extract_entities

    text = "Het telefoonnummer is 12345678."

    entities = extract_entities(text)

    kvk_entities = [e for e in entities if e.type == 'KVK']
    assert len(kvk_entities) == 0


def test_bsn_validation():
    """Test BSN 11-check validation."""
    from cpu_worker.src.ner import _validate_bsn_11check

    # Valid BSN (passes 11-check)
    assert _validate_bsn_11check('111222333')

    # Invalid BSN (fails 11-check)
    assert not _validate_bsn_11check('123456789')


def test_cpv_extraction():
    """Test CPV code extraction."""
    from cpu_worker.src.ner import extract_entities

    text = "De opdracht valt onder CPV-code 45000000-7 (Bouwwerkzaamheden)."

    entities = extract_entities(text)

    cpv_entities = [e for e in entities if e.type == 'CPV']
    assert len(cpv_entities) == 1
    assert cpv_entities[0].value == '45000000-7'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
