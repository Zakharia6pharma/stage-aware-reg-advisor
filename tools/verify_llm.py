"""
tools/verify_llm.py
Phase 2 — Link Verification: Gemini LLM API (google-genai SDK)
Usage:
    python3 tools/verify_llm.py --test      # run verification
    python3 tools/verify_llm.py             # same as --test
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime

# Load .env from project root
project_root = Path(__file__).parent.parent
env_file = project_root / ".env"

if env_file.exists():
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())


def check_dependencies():
    missing = []
    try:
        from google import genai  # noqa: F401
    except ImportError:
        missing.append("google-genai")
    if missing:
        print(f"   ❌ Missing packages: {', '.join(missing)}")
        print(f"      Run: python3 -m pip install {' '.join(missing)}")
        return False
    return True


def verify_gemini():
    from google import genai

    api_key = os.environ.get("LLM_API_KEY", "")
    model_name = os.environ.get("LLM_MODEL", "gemini-2.0-flash")

    if not api_key:
        print("   ❌ FAIL — LLM_API_KEY is not set in .env")
        return False

    print(f"   Provider : gemini")
    print(f"   Model    : {model_name}")
    print(f"   API key  : {api_key[:8]}...{api_key[-4:]} (masked)")

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents="Reply with exactly one word: PASS",
        )
        text = response.text.strip()
        print(f"   Response : '{text}'")
        if "PASS" in text.upper():
            print("✅ PASS — Gemini API connected and responding.")
            return True
        else:
            print("⚠️  WARN — Connected but response was unexpected (connection is working).")
            return True

    except Exception as e:
        error_str = str(e)
        print(f"   ❌ FAIL — Gemini API error: {error_str[:200]}")
        if "API_KEY_INVALID" in error_str or "API key not valid" in error_str:
            print("   → Your LLM_API_KEY appears invalid. Check Google AI Studio.")
        elif "quota" in error_str.lower():
            print("   → Free tier quota exceeded. Wait and retry.")
        elif "not found" in error_str.lower() or "404" in error_str:
            print(f"   → Model '{model_name}' not available. Try: gemini-2.0-flash")
        return False


def main():
    parser = argparse.ArgumentParser(description="Verify Gemini LLM API connection")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()

    print("\n" + "=" * 50)
    print("  LLM LINK VERIFICATION — Phase 2")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)

    print(f"\n[1/2] Checking dependencies...")
    if not check_dependencies():
        sys.exit(1)
    print("      ✅ Dependencies OK")

    print(f"\n[2/2] Testing Gemini API connection...")
    success = verify_gemini()

    print("=" * 50 + "\n")
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
