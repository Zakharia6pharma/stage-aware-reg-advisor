#!/bin/bash
# ─────────────────────────────────────────────────────────────
#  Stage-Aware Regulatory Advisor — Launcher
#  Just run:  ./run.sh
#  Everything is handled automatically.
# ─────────────────────────────────────────────────────────────

# Go to the project folder, no matter where this script is called from
cd "$(dirname "$0")"

# If the virtual environment doesn't exist yet, create and set it up
if [ ! -d ".venv" ]; then
    echo "⚙️  First-time setup: creating Python environment..."
    source ~/.zprofile 2>/dev/null || true
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt --quiet
    echo "✅ Setup complete."
    echo ""
fi

# Activate the virtual environment silently
source .venv/bin/activate

# Run the advisor
python orchestrator.py "$@"
