# SOP-01-INTAKE.md
# Standard Operating Procedure: Context Intake & Stage Detection
# Layer 1 — Architecture | Version: 1.0 | Date: 2026-02-25

---

## Purpose
Parse a medtech company's plain-language description of their situation, map it to a structured intake object, detect their regulatory stage, and surface the single `blocking_question` that drives retrieval.

## Trigger
Called first by the orchestrator. No prior step required.

## Inputs
- Free-text company context (user input via CLI or file)
- Optional: uploaded documents (filenames only at this stage)

## Process

### Step 1: Parse Context
The LLM reads the free-text input and extracts the following fields (see `gemini.md` Schema 1):

| Field | Extraction logic |
|---|---|
| `company_name` | Explicit mention or "the company" |
| `product_description` | What the product does in their words |
| `current_stage` | Map to enum: `idea → prototype → clinical_trial → pre-submission → post-CE → post-swissdamed` |
| `target_market` | Explicit CH / EU / both — if ambiguous, default to `CH+EU` (R-01) |
| `known_device_class` | Explicit or `unknown` |
| `ai_enabled` | Explicit or `unknown` |
| `blocking_question` | The ONE thing they are stuck on (extracted or inferred from context) |

### Step 2: Stage Detection
Map the described situation to the closest `current_stage` value:

| Company says... | Stage |
|---|---|
| "We're still figuring out if we need CE mark" | `prototype` |
| "We have a working device but no clinical data" | `prototype` |
| "We're running a pilot in one hospital" | `clinical_trial` |
| "We have CE mark but want to enter Switzerland" | `post-CE` |
| "We just registered on swissdamed" | `post-swissdamed` |
| "We don't know where we are" | `prototype` (default — most conservative) |

### Step 3: Surfacing the Blocking Question
If the user does not explicitly state a blocking question:
- Infer from the described situation
- Default inference: "What is the first regulatory requirement I need to satisfy to move forward?"

### Step 4: Validate Required Fields
If `product_description` is empty → ask for it before proceeding.
If `target_market` is still ambiguous after parsing → default to `CH+EU` and log inference.
If `current_stage` cannot be mapped → default to `prototype` and log inference.

### Step 5: CH-REP Check (R-05)
If manufacturer country is mentioned and is not CH, AND `target_market` includes CH:
→ Append to intake: `ch_rep_required: true`, flag CRITICAL, cite Swiss MedDO Art. 53

### Step 6: Deadline Check (R-06)
If `target_market` includes CH AND current date ≥ 2026-04-01:
→ Set `deadline_warning: true` — swissdamed registration deadline July 1st, 2026

## Output
Validated `intake` JSON object (Schema 1 from `gemini.md`), written to `.tmp/intake_[session_id].json`

## Error Handling
- If parsing fails → log to `.tmp/routing_log.jsonl` with `status: INTAKE_FAILED` and return error to user with specific missing field
- Never silently default without logging the inference

## Tools Called
`tools/ingest_documents.py` (if documents uploaded)
→ then hands off to **SOP-02-RETRIEVAL**
