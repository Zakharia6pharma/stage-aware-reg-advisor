"""
tools/synthesize_response.py
Layer 3 — Tool: Stage-Appropriate Advisory Response via Gemini
Combines intake + retrieved chunks → single advisory response (SOP-03).

Usage:
    python3 tools/synthesize_response.py --test
    python3 tools/synthesize_response.py --session <session_id>
"""

import os
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime

# ── Load .env ──────────────────────────────────────────────────────────────────
project_root = Path(__file__).parent.parent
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

MAX_CHUNK_CHARS = 1200   # raised: richer context per chunk
MAX_CHUNKS_IN_PROMPT = 6   # raised: more regulatory sources = better citations
MAX_RETRIES = 2

# ── Helpers ────────────────────────────────────────────────────────────────────

# Stage-specific advisory framing — injected into prompt
STAGE_FRAMING = {
    "idea": "This company is at the IDEA stage — they have a concept but no device built. Focus on: (1) whether their concept qualifies as a medical device under MDR Article 2, (2) preliminary classification, (3) regulatory pathway selection. Do NOT discuss QMS, clinical trials, or technical files yet.",
    "prototype": "This company is at the PROTOTYPE stage — they have a working device but no CE mark or clinical data. Focus on: (1) device classification per MDR Annex VIII (especially Rule 11 for software), (2) identifying required conformity assessment route, (3) whether a Notified Body (NB) is required. Do NOT discuss PMCF or post-market yet.",
    "clinical_trial": "This company is at the CLINICAL TRIAL stage — they are running or planning a clinical investigation. Focus on: (1) clinical investigation authorization requirements under MDR Article 62, (2) PMCF obligations under Annex XIV, (3) clinical evaluation report (CER) requirements. Do NOT focus on classification — they likely know their class already.",
    "pre-submission": "This company is at the PRE-SUBMISSION stage — assembling dossier for CE marking. Focus on: (1) technical documentation per MDR Annex II and III, (2) QMS certification per MDR Article 10(9) / ISO 13485, (3) Notified Body selection and engagement. Do NOT repeat classification advice — they need dossier and NB specifics.",
    "post-CE": "This company has CE MARKING and is targeting Switzerland. Focus on: (1) swissdamed registration obligations under Swiss MedDO, (2) CH Representative requirements under MedDO Art. 53, (3) Swiss MRA gap — CE marks are NOT automatically valid for CH market entry. Do NOT rehash EU MDR basics.",
    "post-swissdamed": "This company is POST-REGISTRATION. Focus on: (1) post-market surveillance obligations, (2) vigilance and serious incident reporting per MDR Article 87, (3) PMCF requirements. Do NOT discuss initial registration or classification.",
}


def build_prompt(intake: dict, chunks: list[dict]) -> str:
    """Construct the stage-aware, citation-enforced LLM prompt from SOP-03."""
    stage = intake.get("current_stage", "prototype")
    markets = intake.get("target_market", ["CH+EU"])
    ai_enabled = str(intake.get("ai_enabled", "false")).lower() in ("true", "1", "yes")

    # Format chunks with doc type label
    chunks_text = ""
    for i, c in enumerate(chunks[:MAX_CHUNKS_IN_PROMPT]):
        excerpt = c["chunk_text"][:MAX_CHUNK_CHARS]
        doc_type = c.get("document_type", "General")
        chunks_text += (
            f"\n--- Source {i+1} [{doc_type}] ---\n"
            f"Reference: {c['article_or_section']} ({c['source_document']})\n"
            f"Relevance: {c.get('stage_relevance', '')}\n"
            f"Text:\n{excerpt}\n"
        )

    stage_framing = STAGE_FRAMING.get(stage, "Analyze this request at their stated regulatory stage.")
    market_note = "Both EU MDR (2017/745) AND Swiss MedDO apply — flag CH-specific requirements separately." if any("CH" in m for m in markets) else "EU MDR (2017/745) applies as primary regulation."
    ai_note = "IMPORTANT: This is an AI-enabled device. You MUST include an EU AI Act 2024/1689 risk classification flag in risk_flags, even if the sources don't explicitly cover it. Cite: EU AI Act 2024/1689, Annex III §1; MDCG 2021-24." if ai_enabled else ""

    prompt = f"""You are a senior regulatory affairs expert specializing in EU MDR (2017/745), Swiss MedDO (RS 812.213), and EU AI Act (2024/1689).

You operate in RED TEAM mode. This means:
- You NEVER produce generic advice. Every statement maps to a specific regulation.
- You cite EXACTLY: Article number, Annex number, Rule number, or MDCG document number.
- Your tone is direct, expert, and specific — like a RA consultant billing CHF 450/hr.
- If a citation is not in the provided sources, draw from your expert knowledge of MDR/MedDO/AI Act — but mark it as [knowledge] not [source].

CITATION FORMAT RULES (follow exactly):
  ✅ CORRECT: "MDR Article 10(3)" | "MDR Annex VIII, Rule 11" | "Swiss MedDO Art. 15, al. 1" | "MDCG 2021-24, §3.2"
  ❌ WRONG: "the regulation requires..." | "applicable standards" | "relevant articles" | "check MDR"

STAGE-SPECIFIC FOCUS FOR THIS COMPANY:
{stage_framing}

{market_note}
{ai_note}

COMPANY CONTEXT:
- Company: {intake.get('company_name', 'Unknown')}
- Product: {intake.get('product_description', '')}
- Regulatory Stage: {stage}
- Target Market: {', '.join(markets)}
- Known Device Class: {intake.get('known_device_class', 'unknown')}
- AI-enabled: {ai_enabled}
- Swissdamed Deadline Warning: {intake.get('deadline_warning', False)}
- CH Representative Required: {intake.get('ch_rep_required', False)}
- Blocking Question (their top priority RIGHT NOW): {intake.get('blocking_question', '')}

RETRIEVED REGULATORY SOURCES (use these as primary citations):
{chunks_text}

OUTPUT RULES:
1. immediate_next_action: ONE action only. The single most critical unblocking move for their exact stage. Make it executable (e.g., "Conduct MDR Annex VIII Rule 11 classification analysis for your AI software" not "Review classification requirements").
2. risk_flags: Include 2–5 flags. Each MUST have a citation. Minimum 1 CRITICAL or HIGH if the company has any unresolved conformity or market placement risk.
3. supporting_evidence: Quote the EXACT text from the provided sources. Use short excerpts (max 120 chars). Do not paraphrase.
4. deferred_items: Things that are genuinely NOT relevant at their current stage. Keep this list honest — only defer things that truly don't apply yet.
5. follow_up_question: Ask the ONE question that, if answered, would make the NEXT advisory cycle significantly more precise.

Produce ONLY raw JSON (no markdown fences, no comments) matching EXACTLY this structure:
{{
  "stage_summary": "2-3 sentences: where they are, what the regulatory stakes are at this stage",
  "immediate_next_action": {{
    "action": "Specific, executable action — verb + what + how",
    "citation": "Exact MDR/MedDO/AI Act reference",
    "why_this_now": "Why THIS action unlocks everything else at their stage. Reference their specific situation."
  }},
  "risk_flags": [
    {{ "flag": "Specific risk description tied to their product/stage", "severity": "CRITICAL|HIGH|MEDIUM|LOW", "citation": "Exact reference" }}
  ],
  "supporting_evidence": [
    {{ "chunk_id": "id from sources", "article_or_section": "Article/Annex ref", "excerpt": "exact quoted text from source (max 120 chars)" }}
  ],
  "deferred_items": ["Item that genuinely doesn't apply at this stage — be specific about when it will matter"],
  "follow_up_question": "Single most valuable clarifying question for the next advisory cycle"
}}"""
    return prompt


def call_llm(prompt: str, api_key: str, model: str) -> str:
    """Call Gemini with JSON response mode enforced."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.1,
            max_output_tokens=8192,
            response_mime_type="application/json",
        )
    )
    return response.text.strip()


def extract_json(text: str) -> dict:
    """Extract JSON from LLM response, handling truncation and common deviations."""
    import re
    # Strip markdown code fences
    text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()

    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find the outermost JSON object
    match = re.search(r'\{[\s\S]*\}', text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Attempt to repair truncated JSON by closing open structures
    def repair_truncated(s: str) -> str:
        # Find where the truncation likely occurred and trim to last complete value
        # Strategy: trim to last comma or colon that suggests truncation, then close
        stack = []
        in_string = False
        escape = False
        last_safe = 0
        for idx, ch in enumerate(s):
            if escape:
                escape = False
                continue
            if ch == '\\' and in_string:
                escape = True
                continue
            if ch == '"' and not escape:
                in_string = not in_string
                if not in_string:
                    last_safe = idx + 1
            elif not in_string:
                if ch in '{[':
                    stack.append(ch)
                elif ch == '}' and stack and stack[-1] == '{':
                    stack.pop()
                    last_safe = idx + 1
                elif ch == ']' and stack and stack[-1] == '[':
                    stack.pop()
                    last_safe = idx + 1
                elif ch == ',':
                    last_safe = idx  # don't include trailing comma
        # Trim to last safe position
        trimmed = s[:last_safe].rstrip().rstrip(',')
        # Close open structures in reverse order
        closers = {'{': '}', '[': ']'}
        for opener in reversed(stack):
            trimmed += closers[opener]
        return trimmed

    try:
        repaired = repair_truncated(text)
        result = json.loads(repaired)
        print("   ⚠️  JSON was truncated — repaired and parsed successfully.")
        return result
    except Exception:
        raise json.JSONDecodeError("Could not parse or repair LLM JSON output", text, 0)


def validate_response(data: dict) -> list[str]:
    """Validate required fields per SOP-03. Returns list of missing/invalid fields."""
    errors = []
    if not data.get("immediate_next_action", {}).get("citation", "").strip():
        errors.append("immediate_next_action.citation is empty (R-02 violation)")
    action = data.get("immediate_next_action", {}).get("action", "")
    generic_phrases = ["review regulatory requirements", "consult a regulatory expert", "check the regulations"]
    if any(p in action.lower() for p in generic_phrases):
        errors.append(f"immediate_next_action.action is too generic: '{action}'")
    if "risk_flags" not in data:
        errors.append("risk_flags array missing")
    if not data.get("follow_up_question", "").strip():
        errors.append("follow_up_question is empty")
    return errors


def inject_hard_flags(data: dict, intake: dict) -> dict:
    """Inject deterministic hard-coded flags per Behavioral Rules (non-LLM, SOP-03 Step 3)."""
    risk_flags = data.get("risk_flags", [])

    # R-05: CH-REP Invariant
    if intake.get("ch_rep_required"):
        ch_rep_flag = {
            "flag": "No CH Representative designated. Required for all non-Swiss manufacturers targeting the Swiss market.",
            "severity": "CRITICAL",
            "citation": "Swiss MedDO Art. 53"
        }
        if not any(f.get("citation", "").startswith("Swiss MedDO Art. 53") for f in risk_flags):
            risk_flags.insert(0, ch_rep_flag)

    # R-06: swissdamed Deadline
    if intake.get("deadline_warning"):
        deadline_flag = {
            "flag": "swissdamed mandatory registration deadline is July 1st, 2026. Less than 90 days remain. Immediate action required.",
            "severity": "CRITICAL",
            "citation": "swissdamed Mandatory Registration Mandate, effective 2026-07-01"
        }
        if not any("swissdamed" in f.get("flag", "").lower() and "deadline" in f.get("flag", "").lower() for f in risk_flags):
            risk_flags.insert(0, deadline_flag)

    # R-07: AI Act flag (if not already present)
    if str(intake.get("ai_enabled", "false")).lower() in ("true", "1", "yes"):
        ai_flag_present = any("ai act" in f.get("citation", "").lower() or "ai act" in f.get("flag", "").lower() for f in risk_flags)
        if not ai_flag_present:
            risk_flags.append({
                "flag": "AI-enabled device requires parallel EU AI Act risk classification in addition to MDR classification. SaMD with diagnostic/therapeutic intent is likely High-Risk under EU AI Act Annex III.",
                "severity": "HIGH",
                "citation": "EU AI Act 2024/1689, Annex III §1; MDCG 2021-24"
            })

    data["risk_flags"] = risk_flags
    return data


def render_markdown(data: dict, intake: dict) -> str:
    """Render advisory response as clean markdown (SOP-03 Step 4)."""
    severity_emoji = {"CRITICAL": "🔴", "HIGH": "🟠", "MEDIUM": "🟡", "LOW": "🟢"}
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    company = intake.get("company_name", "Unknown Company")
    stage = intake.get("current_stage", "unknown")

    action = data.get("immediate_next_action", {})
    flags = data.get("risk_flags", [])
    evidence = data.get("supporting_evidence", [])
    deferred = data.get("deferred_items", [])

    lines = [
        f"# Regulatory Advisory Response",
        f"**Company:** {company} | **Stage:** {stage} | **Date:** {now}",
        "",
        "---",
        "",
        "## 📍 Where You Are",
        data.get("stage_summary", ""),
        "",
        "---",
        "",
        "## ⚡ Your Single Next Action",
        f"> **{action.get('action', '')}**",
        f">",
        f"> 📎 *{action.get('citation', '')}*",
        f">",
        f"> {action.get('why_this_now', '')}",
        "",
        "---",
        "",
        "## 🚩 Risk Flags",
    ]

    if flags:
        for f in flags:
            emoji = severity_emoji.get(f.get("severity", "LOW"), "⚪")
            lines.append(f"- {emoji} **[{f.get('severity', '')}]** {f.get('flag', '')}  ")
            lines.append(f"  *→ {f.get('citation', '')}*")
    else:
        lines.append("- ✅ No critical risk flags identified at this stage.")

    lines += ["", "---", "", "## 📄 Supporting Evidence"]
    if evidence:
        for e in evidence:
            lines.append(f"- **{e.get('article_or_section', '')}** — *\"{e.get('excerpt', '')}\"*")
    else:
        lines.append("- *(No specific excerpts cited)*")

    lines += ["", "---", "", "## ⏭️ For Later (Not Now)"]
    if deferred:
        for d in deferred:
            lines.append(f"- {d}")
    else:
        lines.append("- *(Nothing deferred — focus fully on the next action above)*")

    lines += [
        "",
        "---",
        "",
        "## ❓ Next Question to Answer",
        f"> *{data.get('follow_up_question', '')}*",
        "",
    ]

    return "\n".join(lines)


# ── Main ───────────────────────────────────────────────────────────────────────

def synthesize(intake: dict, chunks: list[dict], api_key: str, model: str) -> dict:
    prompt = build_prompt(intake, chunks)

    response_data = None
    for attempt in range(1, MAX_RETRIES + 1):
        print(f"   🤖 Calling {model} (attempt {attempt}/{MAX_RETRIES})...")
        try:
            raw = call_llm(prompt, api_key, model)
            response_data = extract_json(raw)
            errors = validate_response(response_data)
            if errors:
                print(f"   ⚠️  Validation issues: {errors}")
                if attempt < MAX_RETRIES:
                    correction = f"\n\nYour previous response had these issues: {errors}. Fix them. Citation is mandatory (R-02)."
                    prompt += correction
                    continue
                else:
                    print("   ⚠️  Using partial response after max retries.")
            else:
                print("   ✅ Response validated.")
            break
        except Exception as e:
            print(f"   ❌ Attempt {attempt} failed: {e}")
            if attempt == MAX_RETRIES:
                raise

    response_data = inject_hard_flags(response_data, intake)
    response_data["session_id"] = intake.get("session_id", "unknown")
    response_data["generated_at"] = datetime.utcnow().isoformat() + "Z"
    return response_data


def main():
    parser = argparse.ArgumentParser(description="Synthesize advisory response from intake + retrieval")
    parser.add_argument("--session", help="Session ID to load intake + retrieval from .tmp/")
    parser.add_argument("--test", action="store_true", help="Run with synthetic test data")
    args = parser.parse_args()

    api_key = os.environ.get("LLM_API_KEY", "")
    model = os.environ.get("LLM_MODEL", "gemini-2.5-flash")
    if not api_key:
        print("❌ LLM_API_KEY not set in .env")
        sys.exit(1)

    print("\n" + "=" * 55)
    print("  SYNTHESIS TOOL")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Model: {model}")
    print("=" * 55)

    tmp = project_root / ".tmp"

    if args.test:
        session_id = "test-session-001"
        intake = {
            "session_id": session_id,
            "company_name": "TestMedTech AG",
            "product_description": "AI-powered diagnostic software for detecting cardiac anomalies from ECG data",
            "current_stage": "prototype",
            "target_market": ["CH", "EU"],
            "known_device_class": "unknown",
            "ai_enabled": True,
            "blocking_question": "Do we need CE marking before entering the Swiss market, and what classification applies to our AI diagnostic software?",
            "ch_rep_required": False,
            "deadline_warning": True,
        }
        retrieval_path = tmp / f"retrieval_{session_id}.json"
        if retrieval_path.exists():
            with open(retrieval_path) as f:
                chunks = json.load(f)
            print(f"   📂 Loaded {len(chunks)} chunks from retrieval cache.")
        else:
            print("   ⚠️  No retrieval cache found. Run `python3 tools/retrieve_context.py --test` first.")
            print("       Using empty chunk list for synthesis test.")
            chunks = []
    else:
        sid = args.session
        intake_path = tmp / f"intake_{sid}.json"
        retrieval_path = tmp / f"retrieval_{sid}.json"
        if not intake_path.exists():
            print(f"❌ Intake file not found: {intake_path}")
            sys.exit(1)
        with open(intake_path) as f:
            intake = json.load(f)
        with open(retrieval_path) as f:
            chunks = json.load(f)

    response = synthesize(intake, chunks, api_key, model)

    # Save JSON
    tmp.mkdir(parents=True, exist_ok=True)
    reports_dir = tmp / "reports"
    reports_dir.mkdir(exist_ok=True)
    json_out = reports_dir / f"response_{intake['session_id']}.json"
    with open(json_out, "w") as f:
        json.dump(response, f, indent=2)

    # Render and save markdown
    md = render_markdown(response, intake)
    md_out = reports_dir / f"response_{intake['session_id']}.md"
    with open(md_out, "w") as f:
        f.write(md)

    # Print to CLI
    print("\n" + "─" * 55)
    print(md)
    print("─" * 55)
    print(f"\n   💾 JSON → {json_out}")
    print(f"   📝 Markdown → {md_out}")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
