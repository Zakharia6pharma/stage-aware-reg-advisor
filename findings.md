# findings.md — Research & Discoveries Log
# GTM & Evidence Acceleration Engine (MDR/Swissmedic)
# Last Updated: 2026-02-24

---

## 🔍 Research Findings

### F-01: Regulatory Data Sources

#### Swissmedic / swissdamed
- **swissdamed Portal:** https://www.swissdamed.admin.ch/
- **Swissmedic News RSS:** https://www.swissmedic.ch/swissmedic/en/home.html (check for RSS feed availability — to be verified in Link phase)
- **Key Deadline:** July 1st, 2026 — mandatory registration for all medical devices on the Swiss market
- **90-day warning threshold set:** April 1st, 2026 (Rule R-06 in gemini.md)
- **CH-REP requirement:** Swiss MedDO Art. 53 — any non-Swiss manufacturer targeting CH market MUST designate a CH Representative

#### EU MDR & MDCG
- **MDR Regulation:** EU 2017/745 — fully applicable
- **EUDAMED:** https://ec.europa.eu/tools/eudamed/
- **MDCG Guidance hub:** https://health.ec.europa.eu/medical-devices-sector/new-regulations/guidance-mdcg-endorsed-documents-and-other-guidance_en
- **MDCG RSS / Atom feed:** To be identified and verified in Link phase
- **AI Act:** EU 2024/1689 — relevant for `ai_enabled = true` products; risk tier overlay mandatory (Rule R-07)

#### Swiss-EU MRA Gap (Critical Finding)
- Switzerland is NOT part of the EU; however, a Mutual Recognition Agreement (MRA) exists covering medical devices
- Post-2021 collapse of MRA update negotiations, the equivalence has NOT been fully restored
- The gap means: CE-marked devices do NOT automatically qualify for Swiss market entry without additional Swissmedic conformity assessment steps
- **Impact:** Every product targeting both CH+EU must explicitly go through dual-track analysis

---

### F-02: Vector DB Decision

| Option | Pros | Cons |
|---|---|---|
| **FAISS (local)** | Free, no external dependency, fast local search, works offline | No persistence layer by default, manual index management |
| **Pinecone (cloud)** | Managed, persistent, scalable, metadata filtering | Costs money, external dependency, requires API key |

**Recommendation:** Start with **FAISS** for Phase 3 MVP (no external dependency, no cost). Add Pinecone as cloud upgrade in Phase 5 if volume demands.

---

### F-03: LLM Selection Candidates

| Provider | Model | Notes |
|---|---|---|
| Google Gemini | gemini-2.0-flash | Fast, multimodal, good for document analysis |
| OpenAI | gpt-4o | Strong reasoning for regulatory text |
| Anthropic | claude-3-5-sonnet | Excellent for long regulatory PDFs, nuanced citation |

**Recommendation:** Provider to be decided by Zakharia. Architecture is provider-agnostic via `LLM_PROVIDER` env var.

---

### F-04: Regulatory Document Corpus (Static Vault — to be populated)

| Document | Source | Status |
|---|---|---|
| EU MDR 2017/745 (full text) | EUR-Lex | 🔴 Not yet ingested |
| EU AI Act 2024/1689 | EUR-Lex | 🔴 Not yet ingested |
| Swiss MedDO (Medical Devices Ordinance) | admin.ch | 🔴 Not yet ingested |
| MDCG 2021-24 (AI/Software Guidance) | EC Health | 🔴 Not yet ingested |
| swissdamed registration guidance | Swissmedic | 🔴 Not yet ingested |
| MDR Annex I-XVII (full) | EUR-Lex | 🔴 Not yet ingested |

---

### F-05: Architectural Risks & Constraints

1. **RSS Feed Availability:** Not all regulatory bodies publish machine-readable RSS feeds. Manual scraping fallback may be required for Swissmedic.
2. **PDF Chunking Strategy:** Long regulatory PDFs must be chunked carefully to preserve cross-references (e.g., "as defined in Article 2(1)" requires context around it).
3. **Rate Limiting:** EUDAMED API likely has rate limits — build retry logic with exponential backoff from the start.
4. **MRA Gap Complexity:** The Swiss-EU MRA gap is legally nuanced. The classifier must handle edge cases where a product is CE-marked but NOT swissdamed-compliant.
5. **AI Act Interplay:** A software medical device (SaMD) may simultaneously be: MDR Class IIa + EU AI Act High-Risk. Both tracks must run in parallel, not sequentially.

---

## 🔧 Open Questions (To Resolve in Link Phase)

- [ ] Does Swissmedic provide a machine-readable RSS/Atom feed for news? URL TBD.
- [ ] Does MDCG EC page expose a reliable RSS feed or require scraping?
- [ ] What EUDAMED sandbox credentials are available?
- [ ] Is Slack or Teams the preferred notification channel? (Or both?)
- [ ] Preferred LLM provider?
- [ ] Local FAISS or cloud Pinecone?
- [ ] Output format preference for GTM Package: PDF, Notion page, HTML dashboard, or all three?
