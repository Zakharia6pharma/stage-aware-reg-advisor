# gemini.md — Project Constitution
# Stage-Aware Regulatory Advisor (MDR/Swissmedic)
# Last Updated: 2026-02-25 | Version: 0.2.0 (MVP Pivot)
# ⚠️ This file is LAW. Only update when: a schema changes, a rule is added, or architecture is modified.

---

## 🏛️ Project Identity

- **Project Title:** Stage-Aware Regulatory Advisor (MDR/Swissmedic)
- **Owner:** Zakharia Bouzniqa
- **North Star (MVP):** Given a medtech company's description of where they are, search the right documents, and tell them exactly what to do next — in plain language, with citations.
- **Build Philosophy:** One capability done deeply. Ship the core, then layer.
- **Target Users:** Early-to-mid-stage MedTech startups (pre-CE mark or pre-swissdamed registration)
- **Target Markets:** Switzerland (Swissmedic/swissdamed), European Union (MDR/EUDAMED)
- **Critical Deadline in Scope:** swissdamed mandatory registration — July 1st, 2026

---

## �️ MVP Scope (What We Build First)

**The Three-Step Loop — this is the entire MVP:**

```
[1] CONTEXT IN       →  [2] DOCUMENT RETRIEVAL  →  [3] STAGE-APPROPRIATE RESPONSE
Company describes        System finds the right       Short, specific, cited answer
their situation &        sections from MDR/MedDO      for exactly where this company
current stage            for THEIR stage              is right now
```

**What the MVP does NOT do yet (Phase 2+):**
- Live regulatory feed monitoring (Watchtower)
- Autonomous drift alerts (Slack/Teams)
- Full GTM Acceleration Package assembly
- Pilot protocol / KPI generation
- EUDAMED API integration

These features are designed and parked in `architecture/` SOPs — they are not deleted, just deferred.

---

## 📐 Data Schemas (MVP)

### 1. INPUT — Company Context (Flexible, Plain Language First)
```json
{
  "session_id": "string (UUID)",
  "company_name": "string",
  "product_description": "string (free text — what the product does, in their words)",
  "current_stage": "idea | prototype | clinical_trial | pre-submission | post-CE | post-swissdamed",
  "target_market": ["CH", "EU", "CH+EU"],
  "known_device_class": "I | IIa | IIb | III | unknown",
  "ai_enabled": "boolean | unknown",
  "blocking_question": "string (what is the ONE thing they are stuck on right now)",
  "documents_uploaded": ["string (filename)"],
  "intake_timestamp": "ISO 8601"
}
```

> **Note:** `blocking_question` is the most important field. The advisor orients its retrieval around the specific blocker, not a generic sweep.

### 2. RETRIEVAL — Document Chunk Hit
```json
{
  "chunk_id": "string",
  "source_document": "string (e.g., MDR_EU_2017_745.pdf)",
  "article_or_section": "string (e.g., Article 10(3), Annex VIII Rule 11)",
  "chunk_text": "string",
  "relevance_score": "float (0.0–1.0)",
  "stage_relevance": "string (why this chunk applies to the company's current stage)"
}
```

### 3. OUTPUT — Stage-Appropriate Advisory Response
```json
{
  "session_id": "string (UUID)",
  "response_id": "string (UUID)",
  "generated_at": "ISO 8601",
  "stage_summary": "string (1–2 sentences: where this company is in the regulatory journey)",
  "immediate_next_action": {
    "action": "string (specific, actionable — not generic)",
    "citation": "string (Article / Annex / MDCG reference)",
    "why_this_now": "string (why this is the highest-priority item at their stage)"
  },
  "risk_flags": [
    {
      "flag": "string",
      "severity": "CRITICAL | HIGH | MEDIUM | LOW",
      "citation": "string"
    }
  ],
  "supporting_evidence": [
    {
      "chunk_id": "string",
      "article_or_section": "string",
      "excerpt": "string (relevant passage quoted)"
    }
  ],
  "deferred_items": ["string (things that matter later, not now — so we don't overwhelm)"],
  "follow_up_question": "string (one clarifying question to deepen the next cycle)"
}
```

### 4. DEFERRED — Full GTM Package (Phase 2+)
*Schema archived from v0.1.0 — see git history. Not active in MVP.*

---

## ⚖️ Behavioral Rules (Immutable)

### R-01: Swiss-EU Priority Rule
> Always default to the **most restrictive regulation** between Swiss MedDO and EU MDR unless a specific single market is explicitly targeted. If both apply, apply both.

### R-02: Citation Mandate
> Every recommendation and risk flag MUST cite a specific Article, Annex, or MDCG Guideline number.
> - ✅ `"Classify as Class IIa per MDR Annex VIII, Rule 11, §5.1(b)"`
> - ❌ `"This product likely needs a higher classification."`

### R-03: Stage Gate — Answer the Actual Stage
> The advisor MUST match its output to the company's **current stage**, not their desired future state. Do not produce information that is irrelevant to where they are right now. Output `deferred_items` for future-relevant items.

### R-04: Red Team Mandate
> Weak or vague clinical claims MUST be flagged as `CRITICAL` or `HIGH` risk. Optimism is a failure mode.

### R-05: CH-REP Invariant
> If `target_market` includes "CH" AND manufacturer is non-Swiss, then `ch_rep_required = true` ALWAYS. Swiss MedDO Art. 53.

### R-06: swissdamed Deadline Enforcement
> If the product targets the CH market AND the current date is ≥ 2026-04-01, every response MUST include a `DEADLINE_WARNING` flag for the July 1st, 2026 swissdamed registration deadline.

### R-07: AI Act Overlay (MVP: flag only)
> If `ai_enabled = true`, flag that an EU AI Act risk classification is required in addition to MDR. In MVP, this is a flag + pointer to MDCG 2021-24. Full classification engine is Phase 2.

### R-08: Single Next Action
> The MVP output MUST produce exactly **one** `immediate_next_action`. Not a list. Not a roadmap. One thing. The highest-leverage unblocking move for their specific stage.

---

## 🏗️ Architectural Invariants (A.N.T. 3-Layer)

### Layer 1 — Architecture (`architecture/`)
- SOPs written in Markdown. SOP is updated before code.
- **MVP SOPs:** SOP-01 (Intake), SOP-02 (Retrieval), SOP-03 (Response Synthesis)
- **Parked SOPs (Phase 2+):** SOP-04 (Pilot Protocol), SOP-05 (Drift Alert), SOP-06 (Full Report)

### Layer 2 — Navigation (Orchestrator)
- Routes context → retrieval → synthesis in deterministic order.
- Logs routing decisions to `.tmp/routing_log.jsonl`.

### Layer 3 — Tools (`tools/`)
- Atomic Python scripts. One tool = one job.
- **MVP Tools:** `ingest_documents.py`, `retrieve_context.py`, `synthesize_response.py`
- All env vars via `.env`. All intermediates to `.tmp/`.
- Every tool must have a `--test` flag.

---

## 🔌 Integration Registry (MVP: minimal)

| Service | Purpose | MVP? | Status | Credential Key |
|---|---|---|---|---|
| FAISS (local) | Vector DB / semantic search | ✅ YES | 🔴 NOT CONFIGURED | `FAISS_INDEX_PATH` |
| LLM (Gemini / OpenAI) | Response synthesis | ✅ YES | 🔴 NOT CONFIGURED | `LLM_API_KEY`, `LLM_PROVIDER` |
| Swissmedic RSS | Live feed | ⏸️ Phase 2 | — | `SWISSMEDIC_RSS_URL` |
| MDCG EC RSS | Live feed | ⏸️ Phase 2 | — | `MDCG_RSS_URL` |
| Slack API | Drift alerts | ⏸️ Phase 2 | — | `SLACK_BOT_TOKEN` |
| Teams Webhook | Drift alerts | ⏸️ Phase 2 | — | `TEAMS_WEBHOOK_URL` |
| EUDAMED API | Classification lookup | ⏸️ Phase 2 | — | `EUDAMED_API_KEY` |

---

## 📋 Maintenance Log

| Date | Version | Change | Author |
|---|---|---|---|
| 2026-02-24 | 0.1.0 | Initial constitution — full GTM engine scope | System Pilot |
| 2026-02-25 | 0.2.0 | MVP pivot — Stage-Aware Advisor; deferred Phases 2–5 features | System Pilot |
