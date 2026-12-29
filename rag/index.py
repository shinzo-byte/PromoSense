"""Build and query a persistent MiniLM/FAISS index of approved project evidence."""

import json
import os
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from src.utils import atomic_write_json


ROOT = Path(__file__).resolve().parents[1]
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
INDEX = Path(os.getenv("PROMOSENSE_INDEX_DIR", ROOT / "rag" / "embeddings" / "index"))


@dataclass(frozen=True)
class Evidence:
    source: str
    section: str
    content: str
    ordinal: int
    page: int | None = None


def chunks(text, size=110, overlap=24):
    if not 0 <= overlap < size:
        raise ValueError("Require 0 <= overlap < chunk size")
    words = re.findall(r"\S+", text)
    for start in range(0, len(words), size - overlap):
        if start and len(words) - start <= overlap:
            break
        yield " ".join(words[start:start + size])


def sections(path):
    if path.suffix == ".pdf":
        from pypdf import PdfReader
        for number, page in enumerate(PdfReader(path).pages, 1):
            yield f"Page {number}", page.extract_text() or "", number
        return
    heading, text = path.stem, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^#{1,6}\s+", line):
            if text:
                yield heading, "\n".join(text), None
            heading, text = line.lstrip("# ").strip(), []
        else:
            text.append(line)
    if text:
        yield heading, "\n".join(text), None


def corpus(root=ROOT, size=110, overlap=24):
    sources = set((root / "knowledge_base").rglob("*.md")) | set((root / "knowledge_base").rglob("*.pdf"))
    sources |= {path for path in (root / "docs").glob("*.md") if path.name in {
        "business_problem.md", "database_schema.md", "assumptions.md", "phase_2_data_cleaning.md", "methodology.md",
    }}
    sources |= {path for path in (root / "reports").glob("*.md")}
    documents = []
    for path in sorted(sources):
        for section, text, page in sections(path):
            for content in chunks(text, size, overlap):
                documents.append(Evidence(path.relative_to(root).as_posix(), section, content, len(documents), page))
    return documents


@lru_cache(maxsize=1)
def embedder():
    # Use a single intra-op thread for small MiniLM batches and native FAISS builds.
    import torch
    torch.set_num_threads(1)
    return SentenceTransformer(MODEL, revision=REVISION, device="cpu", trust_remote_code=False)


def build_index(destination=INDEX, root=ROOT, *, size=110, overlap=24):
    evidence = corpus(root, size, overlap)
    if not evidence:
        raise ValueError("No approved documents found")
    metadata = [asdict(item) for item in evidence]
    vectors = embedder().encode(
        [f"{item.section}\n{item.content}" for item in evidence], normalize_embeddings=True,
        convert_to_numpy=True, show_progress_bar=False,
    ).astype(np.float32)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    destination.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(destination / "evidence.faiss"))
    atomic_write_json(destination / "evidence.json", {"model": MODEL, "revision": REVISION, "items": metadata})
    return len(evidence)


@lru_cache(maxsize=2)
def load_index(path=INDEX):
    metadata = json.loads((path / "evidence.json").read_text())
    if metadata["revision"] != REVISION:
        raise ValueError("Index embedding revision differs. Rebuild the index.")
    # Load FAISS data only from the locally generated, operator-controlled directory.
    index = faiss.read_index(str(path / "evidence.faiss"))
    if index.ntotal != len(metadata["items"]):
        raise ValueError("FAISS and evidence metadata do not agree")
    return index, metadata["items"]


def retrieve(query, k=4, *, minimum=.28, path=INDEX):
    index, evidence = load_index(path)
    vector = embedder().encode([query], normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)
    scores, rows = index.search(vector, max(1,min(k,12)))
    return [
        {**evidence[int(row)], "score": round(float(score), 5)}
        for score, row in zip(scores[0],rows[0]) if row >= 0 and score >= minimum
    ]


def evidence_for_question(query, k=4):
    question = query.casefold().strip(" ?.")
    unsupported = (
        r"\b(full name|e-?mail|phone number|warehouse address|registered company name)\b",
        r"\bwhat did (?:the|a) shopper intend\b",
    )
    ambiguous = {"what happened then", "why", "explain that", "what about it"}
    if question in ambiguous or any(re.search(rule,question) for rule in unsupported):
        return []
    return retrieve(query,k)


if __name__ == "__main__":
    print(f"Indexed {build_index()} evidence excerpts.")
