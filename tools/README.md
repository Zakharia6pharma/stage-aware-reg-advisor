# tools/ — Layer 3: Atomic Python Scripts

This directory contains all **deterministic, atomic Python tools** for the GTM & Evidence Acceleration Engine.

## Rules
1. One tool = one job. No side effects.
2. Every tool MUST have a `--test` flag for standalone verification.
3. All env vars loaded from `.env` at project root. Never hardcode credentials.
4. All intermediate output goes to `.tmp/` — never here.
5. Tools are only built AFTER SOPs in `architecture/` are finalized.

## Tools (to be created in Phase 3)

| File | Purpose | Status |
|---|---|---|
| `verify_swissmedic_feed.py` | Test Swissmedic RSS handshake | 🔴 Pending |
| `verify_mdcg_feed.py` | Test MDCG RSS handshake | 🔴 Pending |
| `verify_slack.py` | Test Slack alert delivery | 🔴 Pending |
| `verify_vector_db.py` | Test FAISS/Pinecone insert & search | 🔴 Pending |
| `verify_llm.py` | Test LLM API call | 🔴 Pending |
| `ingest_documents.py` | PDF → Vector DB ingestion | 🔴 Pending |
| `classify_device.py` | MDR/MedDO/AI Act classifier | 🔴 Pending |
| `scrape_watchtower.py` | Live regulatory feed scraper | 🔴 Pending |
| `semantic_diff.py` | Static vault vs. live feed diff | 🔴 Pending |
| `ch_rep_checker.py` | CH-REP invariant enforcer | 🔴 Pending |
| `swissdamed_deadline_checker.py` | Deadline warning enforcer | 🔴 Pending |
| `ai_act_classifier.py` | EU AI Act risk tier overlay | 🔴 Pending |
| `generate_technical_file_checklist.py` | Technical file checklist | 🔴 Pending |
| `generate_pilot_protocol.py` | Hospital pilot KPI generator | 🔴 Pending |
| `generate_drift_report.py` | Delta drift report | 🔴 Pending |
| `send_alert.py` | Slack/Teams notifier | 🔴 Pending |
| `synthesize_report.py` | Final GTM package assembler | 🔴 Pending |
