# static_vault/ — Document Corpus (Static Vault)

This directory holds the **official regulatory PDF corpus** — your "Documents of Truth."

## Contents to populate in Phase 2 (Link) and 3 (Architect)

| Document | Filename | Status |
|---|---|---|
| EU MDR 2017/745 (full text) | `MDR_EU_2017_745.pdf` | 🔴 Not ingested |
| EU AI Act 2024/1689 | `EU_AI_Act_2024_1689.pdf` | 🔴 Not ingested |
| Swiss MedDO (Medical Devices Ordinance) | `Swiss_MedDO.pdf` | 🔴 Not ingested |
| MDR Annex I-XVII | `MDR_Annexes.pdf` | 🔴 Not ingested |
| MDCG 2021-24 (AI/Software Guidance) | `MDCG_2021_24.pdf` | 🔴 Not ingested |
| swissdamed Registration Guidance | `swissdamed_registration_guide.pdf` | 🔴 Not ingested |
| Hospital Pilot Best Practice Templates | `pilot_templates/` | 🔴 Not ingested |

## Rules
- Place PDFs here manually or via download script.
- Once placed, run `tools/ingest_documents.py` to embed into the vector DB.
- Do NOT modify these files — they are the source of truth. Annotated copies go to `.tmp/`.
