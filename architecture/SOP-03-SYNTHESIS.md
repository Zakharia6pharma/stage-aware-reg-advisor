# SOP-03-SYNTHESIS.md
# Standard Operating Procedure: Stage-Appropriate Response Synthesis
# Layer 1 — Architecture | Version: 1.0 | Date: 2026-02-25

---

## Purpose
Combine the validated intake and retrieved document chunks into a single, specific, citation-backed advisory response. Enforces R-08 (one next action), R-02 (citation mandate), and R-04 (red team on claims).

## Trigger
Called by orchestrator after SOP-02-RETRIEVAL completes successfully.

## Inputs
- Validated intake JSON (from `.tmp/intake_[session_id].json`)
- Retrieved chunks array (from `.tmp/retrieval_[session_id].json`)

## Process

### Step 1: Construct the LLM Prompt
The prompt template below is FIXED. Do not alter it without updating this SOP first (Architectural Invariant).

```
SYSTEM:
You are a regulatory advisor specializing in EU MDR (2017/745), Swiss MedDO, 
and EU AI Act (2024/1689). You operate in "Red Team" mode: you flag weak 
clinical claims ruthlessly and never generate generic advice. Every 
recommendation you make MUST cite a specific Article, Annex, or MDCG 
Guideline number. If you cannot cite it, do not say it.

You will produce exactly ONE immediate_next_action — the single highest-
leverage unblocking move for this company at their current stage. Not a 
roadmap. Not a list. One action.

USER:
Company Context:
- Product: {product_description}
- Regulatory Stage: {current_stage}
- Target Market: {target_market}
- Known Device Class: {known_device_class}
- AI-enabled: {ai_enabled}
- Blocking Question: {blocking_question}

Retrieved Regulatory Source Sections:
{retrieved_chunks_formatted}

Produce a JSON response matching exactly this structure:
{
  "stage_summary": "1-2 sentences: where this company is in the regulatory journey",
  "immediate_next_action": {
    "action": "specific action — not generic",
    "citation": "exact Article / Annex / MDCG reference",
    "why_this_now": "why this is the highest-priority item at their stage"
  },
  "risk_flags": [
    { "flag": "description", "severity": "CRITICAL|HIGH|MEDIUM|LOW", "citation": "reference" }
  ],
  "supporting_evidence": [
    { "chunk_id": "id", "article_or_section": "ref", "excerpt": "quoted passage" }
  ],
  "deferred_items": ["items that matter later, not now"],
  "follow_up_question": "one clarifying question to deepen the next cycle"
}
```

### Step 2: Validate LLM Response
Before accepting the response, verify:
- [ ] `immediate_next_action.citation` is not empty (R-02)
- [ ] `immediate_next_action.action` is specific (not "review regulatory requirements")
- [ ] `risk_flags` array exists (can be empty but must be present)
- [ ] `follow_up_question` is present and non-generic

If validation fails → retry the LLM call once with an appended instruction:  
`"Your previous response was missing [field]. Correct this. Citation is mandatory."`  
If second attempt also fails → return a `SYNTHESIS_PARTIAL` response with the valid fields only and log the failure.

### Step 3: Apply Hard-Coded Flags (Non-LLM)
After LLM response, deterministically check and append:

**CH-REP Flag (R-05):**  
If `intake.ch_rep_required = true`:
→ Append risk_flag: `{ "flag": "No CH Representative designated. Required for non-Swiss manufacturers targeting Swiss market.", "severity": "CRITICAL", "citation": "Swiss MedDO Art. 53" }`

**swissdamed Deadline Flag (R-06):**  
If `intake.deadline_warning = true`:
→ Append risk_flag: `{ "flag": "swissdamed mandatory registration deadline: July 1st 2026. Current date exceeds 90-day warning threshold.", "severity": "CRITICAL", "citation": "swissdamed registration mandate, 2026" }`

### Step 4: Format Output
Write validated response JSON to `.tmp/reports/response_[session_id].json`

Then render the markdown report for CLI display:

```markdown
# Regulatory Advisory Response
**Company:** [company_name] | **Stage:** [current_stage] | **Date:** [timestamp]

## Where You Are
[stage_summary]

## Your Single Next Action
> **[action]**
> 📎 *[citation]*
> [why_this_now]

## Risk Flags
[for each flag: severity badge + description + citation]

## Supporting Evidence
[for each chunk: article/section + quoted excerpt]

## For Later (Not Now)
[deferred_items as bullet list]

## Next Question to Answer
> [follow_up_question]
```

Save markdown to `.tmp/reports/response_[session_id].md`
Print markdown to terminal.

## Output
- `.tmp/reports/response_[session_id].json` (machine-readable)
- `.tmp/reports/response_[session_id].md` (human-readable, printed to CLI)

## Error Handling
- LLM API error → log `SYNTHESIS_FAILED`, return specific API error to user
- Rate limit hit → wait 10 seconds, retry once. On second failure → halt and log.
- Malformed JSON from LLM → attempt JSON repair, then retry once, then `SYNTHESIS_PARTIAL`

## Cost Guard (Free Tier Protection)
- Model: `gemini-1.5-flash` (free tier, generous limits)
- Max tokens per call: 4096 input + 2048 output
- If retrieved chunks would exceed 4096 tokens → truncate to top 5 chunks and log warning
- Never call the LLM more than 3 times per session (initial + 2 retries max)
