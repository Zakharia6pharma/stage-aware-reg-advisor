# task_plan.md — Stage-Aware Regulatory Advisor
# Protocol: B.L.A.S.T. (MVP-first) | Architecture: A.N.T. 3-Layer
# Last Updated: 2026-02-25 | Version: 0.2.0 (MVP Pivot)

---

## 🎯 North Star (MVP)
Given a medtech company's description of where they are, search the right documents, and tell them exactly what to do next — in plain language, with citations.

---

## ✅ Phase 0: Protocol Initialization

- [x] Discovery Questions answered
- [x] `gemini.md` v0.2.0 — MVP constitution (schemas, rules R-01 to R-08)
- [x] `task_plan.md`, `findings.md`, `progress.md` created
- [x] `.env.template`, `.gitignore` created
- [x] Directory scaffold: `architecture/`, `tools/`, `.tmp/`, `static_vault/`
- [x] MVP pivot confirmed with Zakharia (2026-02-25)

---

## 🏗️ Phase 1: B — Blueprint (3 MVP SOPs)

- [ ] **SOP-01-INTAKE.md** — Context parsing; stage detection; field validation
- [ ] **SOP-02-RETRIEVAL.md** — Vector search logic; blocking-question-first retrieval; chunk ranking
- [ ] **SOP-03-SYNTHESIS.md** — Single-next-action output rule (R-08); citation formatting; deferred items logic

*Parked for Phase 2+: SOP-04 (Pilot Protocol), SOP-05 (Drift Alert), SOP-06 (Full Report)*

---

## ⚡ Phase 2: L — Link (2 MVP Integrations)

- [ ] **LLM verified** → `tools/verify_llm.py --test`
- [ ] **FAISS verified** → `tools/verify_vector_db.py --test`
- [ ] `.env` populated with `LLM_API_KEY` and `LLM_PROVIDER`

*All other integrations (Slack, MDCG RSS, EUDAMED) deferred to Phase 2+*

---

## ⚙️ Phase 3: A — Architect (MVP 3-Layer Build)

### Layer 1: SOPs (via Phase 1 above)

### Layer 2: Navigation
- [ ] `orchestrator.py` — routes: intake → retrieval → synthesis

### Layer 3: Tools
- [ ] `tools/ingest_documents.py` — PDF → chunk → FAISS index
- [ ] `tools/retrieve_context.py` — query FAISS with blocking question + stage context
- [ ] `tools/synthesize_response.py` — LLM call with retrieved chunks → advisory response JSON
- [ ] All 3 tools pass `--test` mode with synthetic inputs

---

## ✨ Phase 4: S — Stylize

- [ ] Response output format decision (CLI pretty-print / markdown / basic UI)
- [ ] Approved by Zakharia

---

## 🛰️ Phase 5: T — Trigger (post-MVP)

- [ ] Packaging and deployment TBD once MVP is validated end-to-end

---

## 🚧 Current Gate
> **Phase 0 complete. Awaiting gemini.md v0.2.0 approval → begin Phase 1 (SOPs).**
