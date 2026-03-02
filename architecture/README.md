# architecture/ — Layer 1: SOPs

This directory contains all **Standard Operating Procedures (SOPs)** for the GTM & Evidence Acceleration Engine.

## Naming Convention
`SOP-[NN]-[AGENT_NAME].md`

## SOPs (to be created in Phase 1 Blueprint)

| File | Agent | Status |
|---|---|---|
| SOP-01-INTAKE_AGENT.md | Product Intake & Validation | 🔴 Pending |
| SOP-02-CLASSIFIER_AGENT.md | MDR/MedDO/AI Act Classifier | 🔴 Pending |
| SOP-03-WATCHTOWER_AGENT.md | Live Regulatory Feed Monitor | 🔴 Pending |
| SOP-04-PILOT_PROTOCOL_AGENT.md | Hospital Pilot KPI Generator | 🔴 Pending |
| SOP-05-DRIFT_ALERT_AGENT.md | Regulatory Drift Detector | 🔴 Pending |
| SOP-06-REPORT_SYNTHESIZER.md | GTM Package Assembler | 🔴 Pending |

## Rule: SOPs first, tools second
If logic changes, the SOP is ALWAYS updated before the code in `tools/`.
