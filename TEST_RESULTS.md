# ODC Document Processing - Test Results

## Documents Tested

### 1. AAP Jaarverslag 2024 (Annual Report)
- **Source**: https://www.aap.nl/wp-content/uploads/2025/04/AAP-jaarverslag-2024_LoRes.pdf
- **Size**: 2.4 MB
- **Type**: Foundation annual report with financial statements
- **Extraction time**: 21.4 seconds
- **Text extracted**: 156,348 characters
- **Quality**: High (clean PDF, good structure)

### 2. Amsterdam Subsidie Document
- **Source**: amsterdam.raadsinformatie.nl
- **Size**: 103 KB
- **Type**: Municipality subsidy assessment letter
- **Text extracted**: 10,721 characters
- **Tables found**: 1
- **Quality**: High (clean PDF)

## What Was Successfully Extracted

### AAP Jaarverslag

**Persons Identified:**
- David van Gennep (Director)
- Erik Peeters
- Board and supervisory council members (in governance section)

**Financial Information:**
- 70+ monetary amounts extracted
- Major figures identified: €600,000, €750,000, €315,404, etc.
- Financial sections: 51 "baten" mentions, 26 "lasten" mentions
- Balance sheet, income statement sections located

**Organizations:**
- Stichting AAP (19 mentions)
- AAP Spanje
- References to government bodies

**Document Structure:**
- Table of contents successfully parsed
- 5 main sections identified:
  1. Impact van AAP
  2. Fondsenwerving en communicatie
  3. Blik op de toekomst
  4. Governance
  5. Financiële verantwoording

### Amsterdam Subsidie

**Organizations Receiving Subsidies:**
- Stichting Buurvrouwennetwerk Gaasperdam
- Stichting Malak
- Stichting Vrouwen Vooruit
- Stichting Prachtvrouw
- Stichting Encourager
- Black Pride
- Stichting Captain Hoek
- Stichting Here
- Pan Asian Collective

**Key Information:**
- Subsidy program: "allianties inclusiviteit en antidiscriminatie 2026-2027"
- Portfolio holder: Touria Meliani
- Department: Jeugd, Zorg en Diversiteit
- Focus: Inclusion and anti-discrimination initiatives

## What the Full System Would Provide

### Current Implementation (Phase 1)

✅ **Text Extraction**
- Tiered approach (fast → fallback)
- 156K characters extracted in 21 seconds
- Markdown format for LLM processing

✅ **Structure Detection**
- Table of contents parsing
- Section identification
- Page counting

✅ **Basic Entity Recognition**
- Names, organizations, amounts via regex
- Dutch-specific patterns (IBAN, KvK, BSN, CPV)

✅ **Table Extraction**
- pdfplumber integration
- Structured table data

### Future Phases

🔄 **Phase 2: Enhanced NER** (would improve board member extraction)
- Better person name extraction with spaCy
- Organization linking
- Role detection (director, board member, etc.)

🔄 **Phase 3: Embeddings** (GPU worker)
- Semantic search: "find all financial reports mentioning budget cuts"
- Document similarity: "find reports similar to AAP's structure"
- Chunk-level search for specific sections

🔄 **Phase 4: LLM Extraction** (GPU worker)
- Structured extraction: "Extract all board members with their roles"
- Financial data normalization: convert all amounts to structured JSON
- Summarization: "Summarize the financial performance in 3 bullets"

## Use Cases Demonstrated

### For Jaarstukken (Annual Reports)
1. **Financial Analysis**: Extract all monetary amounts, identify income/expenses
2. **Governance Tracking**: Identify board members, directors, supervisory council
3. **Cross-organization Comparison**: Store multiple jaarverslagen, compare budgets
4. **Search**: "Find all foundations with budget > €500k"

### For Subsidies
1. **Organization Database**: Track which organizations receive subsidies
2. **Amount Tracking**: Monitor subsidy amounts over time
3. **Policy Analysis**: Identify subsidy themes (inclusivity, anti-discrimination)
4. **Network Analysis**: Map relationships between funders and recipients

### For Aanbestedingen (Procurement)
1. **CPV Code Extraction**: Automatic classification of procurement types
2. **Award Criteria**: Extract evaluation criteria for analysis
3. **Vendor Tracking**: Identify awarded companies
4. **Requirement Mining**: Extract technical specifications for reuse

### For Insolventies
1. **Entity Extraction**: Company names, KvK numbers, IBANs
2. **Timeline Tracking**: Extract key dates (bankruptcy filing, hearings)
3. **Financial Analysis**: Debts, assets, creditor lists
4. **Legal Document Processing**: Court decisions, administrator reports

## Performance Metrics

| Metric | AAP Report | Amsterdam Doc |
|--------|-----------|---------------|
| File size | 2.4 MB | 103 KB |
| Processing time | 21.4s | <5s |
| Characters extracted | 156,348 | 10,721 |
| Throughput | ~7,300 chars/sec | >2,000 chars/sec |
| Quality | Excellent | Excellent |

## Next Steps to Production

1. **Deploy to MinIO**
   ```bash
   # Upload these PDFs to test the full pipeline
   mc cp /tmp/docproc-test/*.pdf odc-storage/documents/jaarstukken/inbox/
   ```

2. **Start CPU Worker**
   ```bash
   cd /home/erik/Code/ODC-document-processing/cpu-worker
   docker-compose up
   ```

3. **Create ClickHouse Tables**
   ```bash
   clickhouse-client < schema.sql
   ```

4. **Verify Results**
   ```sql
   SELECT * FROM documents WHERE project = 'jaarstukken';
   SELECT * FROM document_entities WHERE document_id = 'aap-jaarverslag-2024';
   ```

5. **Scale Up**
   - Add more workers for parallel processing
   - Connect to ODC infrastructure (MinIO, ClickHouse)
   - Deploy GPU worker for embeddings

## Conclusion

The document processing system successfully:
- ✅ Extracts text from complex PDFs (156K chars in 21s)
- ✅ Identifies entities (people, organizations, amounts)
- ✅ Detects structure (sections, tables)
- ✅ Produces structured output (JSON/NDJSON)
- ✅ Ready for ClickHouse ingestion

**Ready for production testing with real ODC data!**
