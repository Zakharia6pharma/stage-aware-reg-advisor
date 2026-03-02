"""
tools/ingest_documents.py
Layer 3 — Tool: PDF + DOCX → Vector DB Ingestion
Reads documents from static_vault/, chunks by article/section, embeds via Gemini, stores in FAISS.

Improvements v2:
- Smarter chunking: handles MDR-style headings (Annex I, Section N, Rule N, Article N, Art. N)
- Overlap sliding window: each chunk overlaps 1 paragraph with previous for cross-ref preservation
- DOCX support via python-docx
- Chunk size increased to 1500 chars (was 3000 cap with only 600 used — wasteful)
- Garbage chunk filter: skip chunks under 150 chars
- Source tagging with document_type (MDR/SwissMedDO/Guidance/etc.) for stage-aware retrieval

Usage:
    python3 tools/ingest_documents.py                    # ingest all docs (PDFs + DOCX)
    python3 tools/ingest_documents.py --file foo.pdf    # ingest one file
    python3 tools/ingest_documents.py --reset           # wipe index and re-ingest all
    python3 tools/ingest_documents.py --test            # ingest a synthetic test doc
    python3 tools/ingest_documents.py --audit           # show index stats, no ingestion
"""

import os
import sys
import json
import pickle
import argparse
import hashlib
import re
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
EMBEDDING_DIM = 3072          # gemini-embedding-001 output dimension
EMBEDDING_MODEL = "gemini-embedding-001"
VAULT_DIR = project_root / os.environ.get("STATIC_VAULT_DIR", "static_vault")
FAISS_INDEX_PATH = project_root / os.environ.get("FAISS_INDEX_PATH", ".tmp/faiss_index")
CHUNK_META_PATH = FAISS_INDEX_PATH.parent / "faiss_metadata.pkl"
MIN_CHUNK_CHARS = 150         # skip garbage chunks below this
CHUNK_CHAR_LIMIT = 1500       # max chars per chunk (up from 600 used in prompt — now we use more)
OVERLAP_PARAGRAPHS = 1        # paragraphs of overlap between adjacent chunks
EMBED_BATCH_SIZE = 10

# Document type classifier (used by retrieval for stage-awareness)
DOC_TYPE_MAP = {
    "CELEX_32017R0745": "EU_MDR",
    "RS-812.213": "Swiss_MedDO",
    "MDCG": "MDCG_Guidance",
    "AI_Act": "EU_AI_Act",
    "bsi-mdr": "Notified_Body_Guidance",
    "tuv-sud": "Notified_Body_Guidance",
    "mdr_mfr_requirements": "Guidance",
    "MDR_GAP": "Gap_Analysis",
    "MDR_IVDR": "Guidance",
    "md_mfr": "Guidance",
    "ivd_mfr": "Guidance",
    "General_Safety": "Notified_Body_Guidance",
}

def classify_doc_type(filename: str) -> str:
    for key, dtype in DOC_TYPE_MAP.items():
        if key.lower() in filename.lower():
            return dtype
    return "General"


# ── Helpers ────────────────────────────────────────────────────────────────────

def load_env_or_exit(key: str) -> str:
    val = os.environ.get(key, "")
    if not val:
        print(f"❌ {key} is not set in .env")
        sys.exit(1)
    return val


def clean_text(text: str) -> str:
    """Clean up PDF extraction artifacts: fix hyphenation, normalize whitespace."""
    # Fix broken hyphenation across lines (common in legal PDFs: "classi-\nfication")
    text = re.sub(r'-\n(\S)', r'\1', text)
    # Collapse multiple blank lines
    text = re.sub(r'\n{3,}', '\n\n', text)
    # Fix space before/after punctuation artifacts
    text = re.sub(r' {2,}', ' ', text)
    return text.strip()


# ── Heading pattern — covers MDR/Swiss MedDO/BSI formats ──────────────────────
#
# Patterns we must handle:
#   MDR full text:   "Article 2", "Annex I", "Annex VIII", "SECTION 1", "Section 3"
#   Swiss MedDO:     "Art. 1", "Art. 15", "Section 1", "Chapitre"
#   BSI guidance:    "Rule 2", "Rule 11", "Annex VIII4"
#   MDCG docs:       "Section 2.1", "§ 4"
#
HEADING_PATTERN = re.compile(
    r'(?m)^(?:'
    r'Article\s+\d+'          # Article 2
    r'|Art\.\s*\d+'           # Art. 15
    r'|Annex\s+[IVXLCDM\d]+'  # Annex VIII / Annex 1
    r'|Rule\s+\d+'            # Rule 11
    r'|Section\s+[\d.]+'      # Section 3 / Section 2.1
    r'|SECTION\s+\d+'         # SECTION 1 (caps)
    r'|§\s*\d+'               # § 4
    r'|Chapitre\s+\d+'        # Chapitre 3 (French)
    r'|Chapter\s+\d+'         # Chapter 3
    r')',
    re.IGNORECASE
)


def split_into_chunks(text: str, source_name: str) -> list[dict]:
    """
    Smart chunking:
    1. Try heading-based splitting with overlap
    2. Fall back to sliding-window paragraph chunking
    """
    text = clean_text(text)
    doc_type = classify_doc_type(source_name)

    # ── Heading-based chunking ──────────────────────────────────────────────
    splits = HEADING_PATTERN.split(text)
    chunks = []

    if len(splits) > 3:  # at least 2 real sections
        # splits alternates: [preamble, heading1, body1, heading2, body2, ...]
        i = 1
        prev_body = ""
        while i < len(splits) - 1:
            heading = splits[i].strip()
            body = splits[i + 1].strip() if i + 1 < len(splits) else ""

            # Prepend tail of previous chunk for overlap
            overlap_prefix = ""
            if prev_body and OVERLAP_PARAGRAPHS > 0:
                paras = [p for p in prev_body.split("\n\n") if p.strip()]
                if paras:
                    overlap_prefix = "\n\n".join(paras[-OVERLAP_PARAGRAPHS:]) + "\n\n"

            combined = f"{heading}\n{overlap_prefix}{body}"

            if len(combined) >= MIN_CHUNK_CHARS:
                # If chunk exceeds limit, split by paragraph within the section
                if len(combined) > CHUNK_CHAR_LIMIT:
                    sub_chunks = _split_long_chunk(heading, body, overlap_prefix, source_name, doc_type)
                    chunks.extend(sub_chunks)
                else:
                    chunks.append(_make_chunk(heading, combined[:CHUNK_CHAR_LIMIT], source_name, doc_type))

            prev_body = body
            i += 2

    # ── Fallback: sliding-window paragraph chunking ─────────────────────────
    if len(chunks) < 3:
        chunks = []
        paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) >= MIN_CHUNK_CHARS]
        window = 3  # paragraphs per chunk
        step = 2    # step size (1 paragraph overlap)

        for i in range(0, len(paragraphs), step):
            window_paras = paragraphs[i:i + window]
            combined = "\n\n".join(window_paras)
            if len(combined) >= MIN_CHUNK_CHARS:
                heading_label = f"Paragraph {i+1}–{i+len(window_paras)}"
                chunks.append(_make_chunk(heading_label, combined[:CHUNK_CHAR_LIMIT], source_name, doc_type))

    return chunks


def _split_long_chunk(heading: str, body: str, prefix: str, source_name: str, doc_type: str) -> list[dict]:
    """Split a single oversized section into overlapping sub-chunks."""
    paras = [p.strip() for p in body.split("\n\n") if p.strip()]
    window = 4
    step = 3
    sub_chunks = []
    for i in range(0, len(paras), step):
        window_paras = paras[i:i + window]
        combined = f"{heading}\n{prefix}" + "\n\n".join(window_paras)
        if len(combined) >= MIN_CHUNK_CHARS:
            sub_chunks.append(_make_chunk(heading, combined[:CHUNK_CHAR_LIMIT], source_name, doc_type))
        prefix = ""  # only prepend overlap on first sub-chunk
    return sub_chunks if sub_chunks else [_make_chunk(heading, f"{heading}\n{body}"[:CHUNK_CHAR_LIMIT], source_name, doc_type)]


def _make_chunk(heading: str, text: str, source_name: str, doc_type: str) -> dict:
    return {
        "source_document": source_name,
        "document_type": doc_type,
        "article_or_section": heading,
        "chunk_text": text,
        "chunk_id": hashlib.md5(text.encode()).hexdigest()[:12],
        "char_count": len(text),
    }


# ── Extractors ─────────────────────────────────────────────────────────────────

def extract_text_from_pdf(pdf_path: Path) -> str:
    from pypdf import PdfReader
    reader = PdfReader(str(pdf_path))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n".join(pages)


def extract_text_from_docx(docx_path: Path) -> str:
    try:
        from docx import Document
        doc = Document(str(docx_path))
        paras = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paras)
    except ImportError:
        print("   ⚠️  python-docx not installed. Install with: pip install python-docx")
        return ""
    except Exception as e:
        print(f"   ⚠️  DOCX extraction failed: {e}")
        return ""


def chunk_document(doc_path: Path) -> list[dict]:
    """Route to correct extractor by file type, then chunk."""
    suffix = doc_path.suffix.lower()
    if suffix == ".pdf":
        text = extract_text_from_pdf(doc_path)
    elif suffix in (".docx", ".doc"):
        text = extract_text_from_docx(doc_path)
    elif suffix == ".txt":
        text = doc_path.read_text(encoding="utf-8", errors="replace")
    else:
        print(f"   ⚠️  Unsupported file type: {suffix} — skipping")
        return []

    if not text.strip():
        print(f"   ⚠️  No text extracted from {doc_path.name}")
        return []

    return split_into_chunks(text, doc_path.name)


# ── Embedding ──────────────────────────────────────────────────────────────────

def embed_texts(texts: list[str], api_key: str) -> list[list[float]]:
    """Embed a list of texts using gemini-embedding-001. Batches of EMBED_BATCH_SIZE."""
    from google import genai
    import time

    client = genai.Client(api_key=api_key)
    embeddings = []

    for i in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[i:i + EMBED_BATCH_SIZE]
        retries = 3
        for attempt in range(retries):
            try:
                result = client.models.embed_content(
                    model=EMBEDDING_MODEL,
                    contents=batch,
                )
                for emb in result.embeddings:
                    embeddings.append(emb.values)
                break
            except Exception as e:
                if attempt < retries - 1:
                    wait = 2 ** attempt
                    print(f"   ⚠️  Batch {i//EMBED_BATCH_SIZE+1} failed ({e}). Retry in {wait}s...")
                    time.sleep(wait)
                else:
                    print(f"   ❌ Batch {i//EMBED_BATCH_SIZE+1} failed after {retries} attempts. Using zero vectors.")
                    for _ in batch:
                        embeddings.append([0.0] * EMBEDDING_DIM)

    return embeddings


# ── FAISS Index Management ─────────────────────────────────────────────────────

def save_index(index, metadata: list[dict]):
    import faiss
    FAISS_INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(FAISS_INDEX_PATH))
    with open(CHUNK_META_PATH, "wb") as f:
        pickle.dump(metadata, f)


def load_index():
    import faiss
    if not FAISS_INDEX_PATH.exists():
        return None, []
    index = faiss.read_index(str(FAISS_INDEX_PATH))
    with open(CHUNK_META_PATH, "rb") as f:
        metadata = pickle.load(f)
    return index, metadata


# ── Ingestion ──────────────────────────────────────────────────────────────────

def ingest_file(doc_path: Path, api_key: str, index, metadata: list[dict]) -> int:
    import faiss
    import numpy as np

    print(f"\n   📄 Ingesting: {doc_path.name}")

    # Skip if already indexed
    existing_sources = {m["source_document"] for m in metadata}
    if doc_path.name in existing_sources:
        print(f"      ⏭️  Already in index — skipping (use --reset to re-ingest all)")
        return 0

    chunks = chunk_document(doc_path)
    if not chunks:
        print(f"      ⚠️  No chunks extracted")
        return 0

    # Filter garbage
    chunks = [c for c in chunks if c["char_count"] >= MIN_CHUNK_CHARS]

    print(f"      Extracted {len(chunks)} chunks. Embedding (avg {sum(c['char_count'] for c in chunks)//len(chunks)} chars/chunk)...")
    texts = [c["chunk_text"] for c in chunks]
    embeddings = embed_texts(texts, api_key)

    matrix = np.array(embeddings, dtype="float32")
    # L2-normalize for cosine similarity via inner product
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1, norms)
    matrix = matrix / norms

    index.add(matrix)
    metadata.extend(chunks)
    print(f"      ✅ {len(chunks)} chunks added (index total: {index.ntotal})")
    return len(chunks)


# ── Audit ──────────────────────────────────────────────────────────────────────

def print_audit(metadata: list[dict]):
    """Print a rich summary of the current index."""
    from collections import Counter
    print("\n" + "=" * 60)
    print("  INDEX AUDIT")
    print("=" * 60)
    print(f"\n  Total chunks: {len(metadata)}")

    sources = Counter(m["source_document"] for m in metadata)
    doc_types = Counter(m.get("document_type", "Unknown") for m in metadata)
    sizes = [m["char_count"] for m in metadata]

    print(f"\n  Chunk size distribution:")
    print(f"    Min: {min(sizes):,} chars  |  Max: {max(sizes):,} chars  |  Avg: {sum(sizes)//len(sizes):,} chars")
    capped = sum(1 for s in sizes if s >= CHUNK_CHAR_LIMIT - 5)
    print(f"    At cap ({CHUNK_CHAR_LIMIT} chars): {capped} chunks ({capped*100//len(sizes)}%) ← smaller = less truncation")
    small = sum(1 for s in sizes if s < 300)
    print(f"    Short (<300 chars): {small} chunks — may be low-signal")

    print(f"\n  By document type:")
    for dtype, count in sorted(doc_types.items(), key=lambda x: -x[1]):
        print(f"    {dtype:<30} {count:3d} chunks")

    print(f"\n  By source file:")
    for src, count in sorted(sources.items(), key=lambda x: -x[1]):
        print(f"    {count:3d}  {src}")

    print()


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Ingest regulatory documents into FAISS vector index")
    parser.add_argument("--file", help="Ingest a specific file from static_vault/")
    parser.add_argument("--test", action="store_true", help="Run with a synthetic test document")
    parser.add_argument("--reset", action="store_true", help="Wipe existing index and re-ingest all documents")
    parser.add_argument("--audit", action="store_true", help="Show index stats without ingesting")
    args = parser.parse_args()

    import faiss
    import numpy as np

    api_key = load_env_or_exit("LLM_API_KEY")

    print("\n" + "=" * 60)
    print("  DOCUMENT INGESTION TOOL v2")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Index: {FAISS_INDEX_PATH}")
    print("=" * 60)

    # Audit only
    if args.audit:
        index, metadata = load_index()
        if not metadata:
            print("\n   ⚠️  Index is empty or does not exist.")
        else:
            print_audit(metadata)
        return

    # Reset
    if args.reset:
        print("\n   🗑️  Resetting index...")
        if FAISS_INDEX_PATH.exists():
            FAISS_INDEX_PATH.unlink()
        if CHUNK_META_PATH.exists():
            CHUNK_META_PATH.unlink()
        index = faiss.IndexFlatIP(EMBEDDING_DIM)
        metadata = []
        print("   ✅ Index wiped.")
    else:
        index, metadata = load_index()
        if index is None:
            index = faiss.IndexFlatIP(EMBEDDING_DIM)
            print(f"\n   🆕 New FAISS index created (dim={EMBEDDING_DIM})")
        else:
            print(f"\n   📂 Loaded existing index ({index.ntotal} vectors, {len(metadata)} chunks)")

    total_added = 0

    if args.test:
        test_text = """
Article 1 General Provisions
This Device Regulation establishes high standards of quality and safety for medical devices placed on the EU market.

Article 2 Definitions
A medical device means any instrument, apparatus, appliance, software, implant, reagent, material or other article intended by the manufacturer to be used for human beings.

Article 10 General obligations of manufacturers
Manufacturers shall ensure that their devices are designed and manufactured in accordance with the requirements of this Regulation.
Manufacturers shall establish, document, implement and maintain a quality management system (QMS).

Annex VIII Classification Rules
Rule 11: Software intended to provide information for decisions with diagnosis or therapeutic purposes is classified as Class IIa.
Software intended to monitor physiological processes is classified as Class IIa.
Software of higher criticality, including those used to make decisions with potentially serious consequences, is Class IIb or III.

Art. 15 Classification principles (Swiss MedDO)
Devices are divided into class I, IIa, IIb and III according to their intended purpose and the risks inherent to them.
Classification is performed in accordance with the rules set out in Annex VIII MDR-EU.
        """
        chunks = split_into_chunks(test_text, "test_regulatory_doc.txt")
        chunks = [c for c in chunks if c["char_count"] >= MIN_CHUNK_CHARS]
        print(f"\n   [TEST MODE] {len(chunks)} chunks from synthetic doc")
        texts = [c["chunk_text"] for c in chunks]
        embeddings = embed_texts(texts, api_key)
        matrix = np.array(embeddings, dtype="float32")
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1, norms)
        matrix = matrix / norms
        index.add(matrix)
        metadata.extend(chunks)
        total_added = len(chunks)
        print(f"   ✅ {len(chunks)} test chunks added")

    elif args.file:
        doc_path = VAULT_DIR / args.file
        if not doc_path.exists():
            # Also try subdirectories
            matches = list(VAULT_DIR.glob(f"**/{args.file}"))
            if matches:
                doc_path = matches[0]
            else:
                print(f"❌ File not found: {doc_path}")
                sys.exit(1)
        total_added += ingest_file(doc_path, api_key, index, metadata)

    else:
        # Ingest all supported docs in static_vault/ recursively
        all_docs = (
            list(VAULT_DIR.glob("**/*.pdf")) +
            list(VAULT_DIR.glob("**/*.docx")) +
            list(VAULT_DIR.glob("**/*.txt"))
        )
        all_docs = [d for d in all_docs if not d.name.startswith(".")]
        if not all_docs:
            print(f"\n   ⚠️  No documents found in {VAULT_DIR}")
            sys.exit(0)
        print(f"\n   Found {len(all_docs)} documents to process...")
        for doc in all_docs:
            total_added += ingest_file(doc, api_key, index, metadata)

    # Save
    save_index(index, metadata)
    print(f"\n   💾 Index saved → {FAISS_INDEX_PATH}")
    print(f"   📊 Total vectors in index: {index.ntotal}")
    print(f"   ✅ Ingestion complete — {total_added} new chunks added this run.")

    if total_added > 0:
        print_audit(metadata)

    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
