"""
tools/retrieve_context.py
Layer 3 — Tool: Stage-Aware Document Retrieval from FAISS

Improvements v2:
- Multi-query fusion: runs 3 semantic queries (blocking Q, stage context, market/product) and deduplicates
- Document-type priority filter: Switzerland-targeting queries prefer Swiss_MedDO + EU_MDR chunks
- Relevance floor lifted to 0.30 (tighter quality — fewer junk results)
- Returns TOP_K_FINAL=6 high-quality chunks (was 7 with duplicates)
- Stage signal is now injected into queries, not just as a post-hoc bonus
- Chunk deduplication by chunk_id across query results

Usage:
    python3 tools/retrieve_context.py --test
    python3 tools/retrieve_context.py --intake .tmp/intake_abc123.json
"""

import os
import sys
import json
import pickle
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

# ── Constants ──────────────────────────────────────────────────────────────────
EMBEDDING_DIM = 3072
EMBEDDING_MODEL = "gemini-embedding-001"
FAISS_INDEX_PATH = project_root / os.environ.get("FAISS_INDEX_PATH", ".tmp/faiss_index")
CHUNK_META_PATH = FAISS_INDEX_PATH.parent / "faiss_metadata.pkl"
MIN_RELEVANCE_SCORE = 0.30    # cosine similarity floor (raised from 0.25)
TOP_K_PER_QUERY = 8           # candidates per sub-query before dedup
TOP_K_FINAL = 6               # final chunks sent to synthesis

# Stage → descriptive retrieval context (injected into queries)
STAGE_CONTEXT = {
    "idea": "early concept stage, not yet built, needs regulatory classification and pathway overview",
    "prototype": "working prototype, no CE mark, figuring out device classification, conformity assessment route, and regulatory pathway",
    "clinical_trial": "running clinical investigation or pilot, needs clinical evaluation requirements, PMCF, clinical data obligations",
    "pre-submission": "assembling technical file and dossier, engaging Notified Body, QMS requirements, audit preparation",
    "post-CE": "CE mark obtained, seeking Swiss market entry, swissdamed registration, MRA gap considerations",
    "post-swissdamed": "registered on swissdamed, post-market surveillance, vigilance reporting obligations",
}

# Stage → high-value regulatory keywords for query enrichment
STAGE_KEYWORDS = {
    "idea":           "definition medical device intended purpose classification scope requirements",
    "prototype":      "device classification Annex VIII Rule 11 Class IIa IIb III software SaMD conformity assessment route",
    "clinical_trial": "clinical evaluation clinical investigation PMCF Annex XIV clinical data evidence requirements Article 62",
    "pre-submission": "technical documentation Annex II Annex III quality management system QMS Notified Body audit ISO 13485",
    "post-CE":        "Swiss MedDO swissdamed authorized representative CH-REP Art 53 Swiss market recognition mutual recognition agreement",
    "post-swissdamed":"post-market surveillance PMCF vigilance serious incident reporting MDR Article 87",
}

# Market → preferred document types (boosted in scoring)
MARKET_DOC_PRIORITY = {
    "CH": ["Swiss_MedDO", "EU_MDR"],     # Swiss MedDO is primary law
    "EU": ["EU_MDR", "Notified_Body_Guidance"],
    "CH+EU": ["Swiss_MedDO", "EU_MDR", "Notified_Body_Guidance"],
}


# ── Helpers ────────────────────────────────────────────────────────────────────

def load_index():
    import faiss
    if not FAISS_INDEX_PATH.exists():
        return None, []
    index = faiss.read_index(str(FAISS_INDEX_PATH))
    with open(CHUNK_META_PATH, "rb") as f:
        metadata = pickle.load(f)
    return index, metadata


def embed_query(query: str, api_key: str) -> list[float]:
    from google import genai
    import numpy as np

    client = genai.Client(api_key=api_key)
    try:
        result = client.models.embed_content(model=EMBEDDING_MODEL, contents=query)
        vec = result.embeddings[0].values
    except Exception as e:
        print(f"   ⚠️  Embedding failed: {e}. Using zero vector.")
        vec = [0.0] * EMBEDDING_DIM

    arr = [float(v) for v in vec]
    arr_np = __import__("numpy").array(arr, dtype="float32")
    norm = float((arr_np ** 2).sum() ** 0.5)
    if norm > 0:
        arr_np = arr_np / norm
    return arr_np.tolist()


def build_queries(intake: dict) -> list[tuple[str, str, float]]:
    """
    Build multiple semantic queries to cover different retrieval angles.
    Returns list of (query_text, label, weight) tuples.
    Weight determines how much this query's scores count in fusion.
    """
    blocking_q = intake.get("blocking_question", "")
    product = intake.get("product_description", "")[:200]
    stage = intake.get("current_stage", "prototype")
    markets = intake.get("target_market", ["CH+EU"])
    ai_enabled = str(intake.get("ai_enabled", "false")).lower() in ("true", "1", "yes")

    stage_ctx = STAGE_CONTEXT.get(stage, "")
    stage_kw = STAGE_KEYWORDS.get(stage, "")
    market_str = " and ".join(markets)

    queries = [
        # Q1: Primary — blocking question + stage context (highest weight)
        (
            f"{blocking_q} {stage_ctx} {stage_kw}",
            "primary",
            1.0
        ),
        # Q2: Product + market framing (good for classification and market-specific rules)
        (
            f"regulatory requirements for {product} targeting {market_str} market {stage_ctx}",
            "product_market",
            0.75
        ),
        # Q3: Stage-specific keywords only (catches articles not in Q1/Q2)
        (
            f"{stage_kw} {market_str} medical device manufacturer obligations",
            "stage_keywords",
            0.60
        ),
    ]

    # Q4: AI Act supplement if ai_enabled
    if ai_enabled:
        queries.append((
            "EU AI Act 2024 medical device software SaMD high risk classification Annex III MDCG 2021-24",
            "ai_act",
            0.80
        ))

    # Q5: Swiss-specific if CH in market
    if any("CH" in m for m in markets):
        queries.append((
            f"Swiss MedDO swissdamed registration Art 53 CH representative authorized representative Switzerland {stage_ctx}",
            "swiss_specific",
            0.80
        ))

    return queries


def doc_type_boost(chunk: dict, markets: list[str]) -> float:
    """Boost score for chunks from documents that match the target market."""
    doc_type = chunk.get("document_type", "General")
    # Determine priority list
    priority_types = set()
    for m in markets:
        market_key = "CH+EU" if len(markets) > 1 else m
        priority_types.update(MARKET_DOC_PRIORITY.get(market_key, []))
        priority_types.update(MARKET_DOC_PRIORITY.get(m, []))

    if doc_type in priority_types:
        return 0.05  # small but meaningful boost
    return 0.0


def annotate_stage_relevance(chunk: dict, stage: str) -> str:
    keywords = STAGE_KEYWORDS.get(stage, "").lower().split()
    text_lower = chunk["chunk_text"].lower()
    matched = [kw for kw in keywords if len(kw) > 4 and kw in text_lower]
    doc_type = chunk.get("document_type", "General")
    if matched:
        return f"Relevant to {stage} stage ({doc_type}) — covers: {', '.join(matched[:4])}"
    return f"General regulatory context ({doc_type}, stage: {stage})"


# ── Core retrieval ─────────────────────────────────────────────────────────────

def retrieve(intake: dict, api_key: str) -> list[dict]:
    import numpy as np

    index, metadata = load_index()
    if index is None:
        print(f"❌ FAISS index not found at {FAISS_INDEX_PATH}")
        print("   Run: python3 tools/ingest_documents.py")
        sys.exit(1)

    if index.ntotal == 0:
        print("❌ FAISS index is empty. Run: python3 tools/ingest_documents.py")
        sys.exit(1)

    stage = intake.get("current_stage", "prototype")
    markets = intake.get("target_market", ["CH+EU"])
    blocking_q = intake.get("blocking_question", "")

    queries = build_queries(intake)
    print(f"   🔍 Blocking Q: '{blocking_q[:70]}...' [{stage}]")
    print(f"   Running {len(queries)} retrieval queries...")

    # ── Multi-query fusion ─────────────────────────────────────────────────
    # score_map: chunk_id → best fused score
    score_map: dict[str, float] = {}
    chunk_map: dict[str, dict] = {}

    for query_text, label, weight in queries:
        query_vec = embed_query(query_text, api_key)
        query_np = np.array([query_vec], dtype="float32")

        k = min(TOP_K_PER_QUERY, index.ntotal)
        distances, indices = index.search(query_np, k=k)

        for dist, idx in zip(distances[0], indices[0]):
            if idx < 0 or idx >= len(metadata):
                continue
            chunk = metadata[idx]
            base_score = float(dist)

            if base_score < MIN_RELEVANCE_SCORE:
                continue

            # Apply weight + market/doc-type boost
            boost = doc_type_boost(chunk, markets)
            weighted_score = (base_score * weight) + boost
            cid = chunk["chunk_id"]

            # Fusion: take max score across queries (RRF-style max)
            if cid not in score_map or weighted_score > score_map[cid]:
                score_map[cid] = weighted_score
                chunk_map[cid] = chunk

    # ── Build result list ──────────────────────────────────────────────────
    results = []
    for cid, chunk in chunk_map.items():
        results.append({
            "chunk_id": cid,
            "source_document": chunk["source_document"],
            "document_type": chunk.get("document_type", "General"),
            "article_or_section": chunk["article_or_section"],
            "chunk_text": chunk["chunk_text"],
            "relevance_score": round(score_map[cid], 4),
            "stage_relevance": annotate_stage_relevance(chunk, stage),
        })

    # Sort by fused score, cap to TOP_K_FINAL
    results.sort(key=lambda r: r["relevance_score"], reverse=True)

    # Ensure source diversity: don't let one document dominate
    diverse_results = _diversify(results, max_per_source=3)
    diverse_results = diverse_results[:TOP_K_FINAL]

    print(f"   ✅ {len(diverse_results)} unique chunks retrieved (from {len(results)} candidates)")
    for i, r in enumerate(diverse_results):
        print(f"      [{i+1}] score={r['relevance_score']:.3f} | {r['document_type']:<25} | {r['article_or_section'][:30]}")

    return diverse_results


def _diversify(results: list[dict], max_per_source: int = 3) -> list[dict]:
    """Ensure no single source file dominates. Keep top-scored chunks per source."""
    seen: dict[str, int] = {}
    out = []
    for r in results:
        src = r["source_document"]
        count = seen.get(src, 0)
        if count < max_per_source:
            out.append(r)
            seen[src] = count + 1
    return out


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Retrieve context chunks for a company intake")
    parser.add_argument("--intake", help="Path to intake JSON file")
    parser.add_argument("--test", action="store_true", help="Run with synthetic test intake")
    args = parser.parse_args()

    api_key = os.environ.get("LLM_API_KEY", "")
    if not api_key:
        print("❌ LLM_API_KEY not set in .env")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("  RETRIEVAL TOOL v2")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    if args.test:
        intake = {
            "session_id": "test-session-001",
            "company_name": "TestMedTech AG",
            "product_description": "AI-powered diagnostic software for detecting cardiac anomalies from ECG data",
            "current_stage": "prototype",
            "target_market": ["CH", "EU"],
            "known_device_class": "unknown",
            "ai_enabled": True,
            "blocking_question": "Do we need CE marking before entering the Swiss market, and what classification applies to our AI diagnostic software?",
        }
    elif args.intake:
        with open(args.intake) as f:
            intake = json.load(f)
    else:
        print("❌ Provide --intake <file> or --test")
        sys.exit(1)

    results = retrieve(intake, api_key)

    out_path = project_root / ".tmp" / f"retrieval_{intake.get('session_id', 'test')}.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n   💾 Saved → {out_path}")
    print("=" * 60 + "\n")
    return results


if __name__ == "__main__":
    main()
