"""
orchestrator.py
Layer 2 — Navigation: Routes intake → retrieve → synthesize in deterministic order.
Logs every routing decision to .tmp/routing_log.jsonl.

Usage:
    python3 orchestrator.py                         # interactive mode
    python3 orchestrator.py --intake intake.json   # from file
    python3 orchestrator.py --test                 # end-to-end smoke test
"""

import os
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone

# ── Load .env ──────────────────────────────────────────────────────────────────
project_root = Path(__file__).parent
env_file = project_root / ".env"
if env_file.exists():
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())

import warnings
warnings.filterwarnings("ignore")

import uuid
TMP = project_root / ".tmp"
TMP.mkdir(exist_ok=True)
ROUTING_LOG = TMP / "routing_log.jsonl"


# ── Routing Log ────────────────────────────────────────────────────────────────

def log(session_id: str, step: str, status: str, detail: str = ""):
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "step": step,
        "status": status,
        "detail": detail,
    }
    with open(ROUTING_LOG, "a") as f:
        f.write(json.dumps(entry) + "\n")


# ── Step 1: Parse Context ──────────────────────────────────────────────────────

def parse_context_via_llm(raw_text: str, api_key: str, model: str) -> dict:
    """Use Gemini to extract structured intake from free-text company description."""
    from google import genai
    from google.genai import types
    from datetime import date
    import re

    client = genai.Client(api_key=api_key)
    today = date.today().isoformat()

    prompt = f"""You are a regulatory intake parser for MedTech companies.
Return ONLY raw JSON (no markdown), matching this exact schema:
{{
  "company_name": "string or 'Unknown'",
  "product_description": "string — what the product does",
  "current_stage": "idea|prototype|clinical_trial|pre-submission|post-CE|post-swissdamed",
  "target_market": ["CH", "EU"] or ["CH"] or ["EU"],
  "known_device_class": "I|IIa|IIb|III|unknown",
  "ai_enabled": true or false,
  "manufacturer_country": "ISO 3166-1 two-letter code or null",
  "blocking_question": "the single most pressing regulatory question RIGHT NOW. Extract from their text if stated. Otherwise derive the most specific question from their stage. NEVER use generic fallbacks like 'What is my first regulatory requirement?'."
}}

STAGE MAPPING — use ALL textual signals:
- "idea"            → concept only, no device built yet
- "prototype"       → device built/tested, NO clinical activity started yet
- "clinical_trial"  → ANY of these: running/completed clinical trial, patient injections done or ongoing, treating patients in study, data analysis of trial results, clinical-stage company, first-in-human, feasibility study with patients, hospital pilot with patients, clinical investigation
- "pre-submission"  → clinical data collected, writing technical file, CE dossier assembly, engaging Notified Body, audit planning
- "post-CE"         → CE mark obtained, seeking Swiss recognition, MRA transition
- "post-swissdamed" → registered on swissdamed, post-market phase in CH

CRITICAL EXAMPLES (must follow these exactly):
- "clinical-stage company" / "completed patient injections" / "55 patients treated" / "first clinical trial" / "data analysis phase" → stage = "clinical_trial"
- "preparing technical documentation" / "engaging Notified Body" → stage = "pre-submission"
- "CE marked" / "entering the Swiss market" → stage = "post-CE"

Today: {today}

COMPANY DESCRIPTION:
{raw_text}"""

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            max_output_tokens=1024,
            response_mime_type="application/json",
        )
    )
    text = re.sub(r"```(?:json)?", "", response.text).strip().rstrip("`")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r'\{[\s\S]*\}', text)
        data = json.loads(match.group()) if match else {}
    return data


def run_intake(raw_input, api_key: str, model: str, session_id: str) -> dict:
    """Step 1: Parse company context and build validated intake object."""
    if raw_input is None:
        print("\n" + "=" * 55)
        print("  📋 COMPANY CONTEXT")
        print("=" * 55)
        print("Describe your product and where you are in the regulatory journey.")
        print("Include: what it does, target market (CH/EU), any certifications you have.")
        print("Type your description, then press Enter twice when done:\n")
        lines = []
        try:
            while True:
                line = input()
                if line == "" and lines and lines[-1] == "":
                    break
                lines.append(line)
        except EOFError:
            pass
        raw_input = "\n".join(lines).strip()

    if not raw_input:
        print("❌ No input provided.")
        sys.exit(1)

    print("\n   [1/3] 🔍 Parsing company context...")
    log(session_id, "INTAKE", "STARTED", f"Input length: {len(raw_input)} chars")

    parsed = parse_context_via_llm(raw_input, api_key, model)

    # Build intake object
    from datetime import date
    intake = {
        "session_id": session_id,
        "company_name": parsed.get("company_name", "Unknown"),
        "product_description": parsed.get("product_description", raw_input[:500]),
        "current_stage": parsed.get("current_stage", "prototype"),
        "target_market": parsed.get("target_market", ["CH+EU"]),
        "known_device_class": parsed.get("known_device_class", "unknown"),
        "ai_enabled": parsed.get("ai_enabled", False),
        "manufacturer_country": parsed.get("manufacturer_country"),
        "blocking_question": parsed.get("blocking_question", "What is my first regulatory requirement?"),
        "intake_timestamp": datetime.utcnow().isoformat() + "Z",
        # Derived flags (deterministic — not LLM)
        "ch_rep_required": False,
        "deadline_warning": False,
    }

    # R-05: CH-REP check
    mfr_country = (parsed.get("manufacturer_country") or "").upper()
    target = intake["target_market"]
    if mfr_country and mfr_country != "CH" and any(m in ["CH", "CH+EU"] for m in target):
        intake["ch_rep_required"] = True

    # R-06: Deadline check (warning if >= 2026-04-01 and CH in target)
    today = date.today()
    warning_date = date(2026, 4, 1)
    if today >= warning_date and any(m in ["CH", "CH+EU"] for m in target):
        intake["deadline_warning"] = True

    # Save intake
    intake_path = TMP / f"intake_{session_id}.json"
    with open(intake_path, "w") as f:
        json.dump(intake, f, indent=2)

    log(session_id, "INTAKE", "COMPLETE", f"Stage: {intake['current_stage']}, Market: {intake['target_market']}")
    print(f"      Company : {intake['company_name']}")
    print(f"      Stage   : {intake['current_stage']}")
    print(f"      Market  : {', '.join(intake['target_market'])}")
    print(f"      Blocker : {intake['blocking_question'][:80]}...")
    if intake["ch_rep_required"]:
        print(f"      🔴 CH-REP required (Swiss MedDO Art. 53)")
    if intake["deadline_warning"]:
        print(f"      🔴 swissdamed deadline warning: July 1st, 2026")

    return intake


# ── Step 2: Retrieve ───────────────────────────────────────────────────────────

def run_retrieve(intake: dict, api_key: str) -> list[dict]:
    """Step 2: Call retrieve_context.py logic directly."""
    sys.path.insert(0, str(project_root / "tools"))
    from retrieve_context import retrieve

    log(intake["session_id"], "RETRIEVAL", "STARTED")
    print("\n   [2/3] 📚 Retrieving relevant document sections...")

    try:
        chunks = retrieve(intake, api_key)
    except SystemExit:
        log(intake["session_id"], "RETRIEVAL", "FAILED", "FAISS index not found")
        print("\n   ❌ Vector index is empty. Ingest documents first:")
        print("      python3 tools/ingest_documents.py --test")
        print("   Continuing with empty context (response quality will be limited).")
        chunks = []

    log(intake["session_id"], "RETRIEVAL", "COMPLETE", f"{len(chunks)} chunks retrieved")
    return chunks


# ── Step 3: Synthesize ─────────────────────────────────────────────────────────

def run_synthesize(intake: dict, chunks: list[dict], api_key: str, model: str) -> dict:
    """Step 3: Call synthesize_response.py logic directly."""
    sys.path.insert(0, str(project_root / "tools"))
    from synthesize_response import synthesize, render_markdown

    log(intake["session_id"], "SYNTHESIS", "STARTED")
    print("\n   [3/3] ✍️  Generating advisory response...")

    response = synthesize(intake, chunks, api_key, model)

    # Save + render
    reports_dir = TMP / "reports"
    reports_dir.mkdir(exist_ok=True)
    sid = intake["session_id"]

    with open(reports_dir / f"response_{sid}.json", "w") as f:
        json.dump(response, f, indent=2)

    md = render_markdown(response, intake)
    md_path = reports_dir / f"response_{sid}.md"
    with open(md_path, "w") as f:
        f.write(md)

    log(intake["session_id"], "SYNTHESIS", "COMPLETE", f"Report: {md_path}")
    return response, md, md_path


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Stage-Aware Regulatory Advisor — Orchestrator")
    parser.add_argument("--intake", help="Path to a pre-built intake JSON file")
    parser.add_argument("--test", action="store_true", help="End-to-end smoke test with synthetic company")
    parser.add_argument("--session", help="Custom session ID (default: auto-generated UUID)")
    args = parser.parse_args()

    api_key = os.environ.get("LLM_API_KEY", "")
    model = os.environ.get("LLM_MODEL", "gemini-2.5-flash")

    if not api_key:
        print("❌ LLM_API_KEY not set in .env")
        sys.exit(1)

    session_id = args.session or str(uuid.uuid4())[:8]

    print("\n" + "=" * 55)
    print("  🏥 STAGE-AWARE REGULATORY ADVISOR")
    print(f"  Session: {session_id} | {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 55)

    log(session_id, "ORCHESTRATOR", "STARTED", f"Model: {model}")

    # ── Intake ─────────────────────────────────────────────────────────────────
    if args.test:
        raw = (
            "We are a Swiss-based startup building an AI software that analyzes ECG data "
            "to detect early signs of atrial fibrillation. We have a working prototype but "
            "no CE mark yet. We want to run a pilot in a Swiss hospital next quarter. "
            "We're not sure what device class we fall under or whether we need swissdamed "
            "registration before the pilot. Our main question is: what do we need to do "
            "first to run a legal hospital pilot in Switzerland?"
        )
        intake = run_intake(raw, api_key, model, session_id)
    elif args.intake:
        with open(args.intake) as f:
            intake = json.load(f)
        intake["session_id"] = session_id
        print(f"\n   [1/3] ✅ Loaded intake from file: {args.intake}")
    else:
        intake = run_intake(None, api_key, model, session_id)

    # ── Retrieve ───────────────────────────────────────────────────────────────
    chunks = run_retrieve(intake, api_key)

    # ── Synthesize ─────────────────────────────────────────────────────────────
    response, md, md_path = run_synthesize(intake, chunks, api_key, model)

    # ── Output ─────────────────────────────────────────────────────────────────
    print("\n" + "═" * 55)
    print(md)
    print("═" * 55)
    print(f"\n   📝 Full report saved: {md_path}")
    print(f"   🗂️  Session log:      {ROUTING_LOG}")
    print("=" * 55 + "\n")

    log(session_id, "ORCHESTRATOR", "COMPLETE")


if __name__ == "__main__":
    main()
