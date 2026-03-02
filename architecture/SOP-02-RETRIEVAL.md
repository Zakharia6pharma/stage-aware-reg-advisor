# SOP-02-RETRIEVAL.md
# Standard Operating Procedure: Stage-Aware Document Retrieval
# Layer 1 — Architecture | Version: 1.0 | Date: 2026-02-25

---

## Purpose
Given a validated intake object, retrieve the most relevant document chunks from the FAISS vector index — focused on the company's `blocking_question` and filtered by their `current_stage`. Return ranked, annotated chunks to the synthesis layer.

## Trigger
Called by orchestrator after SOP-01-INTAKE completes successfully.

## Inputs
- Validated intake JSON (from `.tmp/intake_[session_id].json`)
- FAISS index (at `FAISS_INDEX_PATH` from `.env`)

## Pre-condition Check
If FAISS index does not exist at `FAISS_INDEX_PATH` → halt with error: "Static vault not ingested. Run: `python tools/ingest_documents.py`"

## Process

### Step 1: Construct Primary Query
The primary query sent to FAISS is the `blocking_question`, optionally augmented:

```
"[blocking_question] — context: [product_description] — stage: [current_stage] — market: [target_market]"
```

This ensures the vector search is anchored to the specific problem, not a generic product description.

### Step 2: Retrieve Top-N Chunks
- Query FAISS with the primary query string
- Retrieve top **10** chunks by cosine similarity score
- Minimum relevance threshold: **0.60** — chunks below this are discarded

### Step 3: Stage Relevance Filtering
For each returned chunk, annotate with `stage_relevance`:

| Company stage | Prioritize chunks about... |
|---|---|
| `idea` / `prototype` | Classification rules, intended purpose definition, Annex VIII |
| `clinical_trial` | Clinical evaluation requirements, PMCF, Annex XIV |
| `pre-submission` | Technical file, Notified Body selection, QMS requirements |
| `post-CE` | Swiss MedDO conformity, swissdamed registration, CH-REP |
| `post-swissdamed` | Post-market surveillance, vigilance reporting |

Chunks that are stage-irrelevant are moved to a `deferred_pool` — not discarded, but not surfaced in the primary response.

### Step 4: AI Act Supplement (R-07)
If `intake.ai_enabled = true`:
- Run a secondary query: `"EU AI Act 2024/1689 medical device software risk classification"`
- Add top 3 results to retrieval output with tag `ai_act_relevant: true`

### Step 5: CH-REP Supplement (R-05)
If `intake.ch_rep_required = true`:
- Add targeted chunk lookup: `"Swiss MedDO Art. 53 authorized representative"`
- Include in retrieval output with tag `critical_flag: true`

### Step 6: Rank Final Chunks
Return max **7 chunks** to synthesis layer, ranked by:
1. Relevance score (FAISS cosine similarity)
2. Stage alignment (exact stage match ranked higher)
3. Critical flag (CRITICAL flags always included regardless of score)

## Output
Array of `retrieval` objects (Schema 2 from `gemini.md`), written to `.tmp/retrieval_[session_id].json`

## Error Handling
- Score below threshold for all chunks → log warning, return best available with low-confidence note
- FAISS read error → halt, log `RETRIEVAL_FAILED`, return specific error to user
- Zero results → return guidance: "No relevant chunks found. Check that static vault is ingested: `python tools/ingest_documents.py`"

## Tools Called
`tools/retrieve_context.py`
→ then hands off to **SOP-03-SYNTHESIS**
