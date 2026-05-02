"""
HomeschoolAI — rag/retriever.py  [NEW FILE]
Persistent vector store using numpy (no FAISS dependency).
Stores chunk text + embeddings as .npz files in data/vector_store/.
Uses cosine similarity for retrieval.
"""
import os
import sys
import json
import numpy as np
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import VECTOR_DIR, TOP_K_RESULTS, EMBED_DIM
from rag.embedder import embed_texts, embed_query, get_embedding_dim

# In-memory index: loaded once at startup
_chunks:   list      = []   # list of str
_sources:  list      = []   # list of str (filename:chunk_idx)
_vectors:  Optional[np.ndarray] = None   # shape (N, dim)

_INDEX_NPZ  = os.path.join(VECTOR_DIR, "index.npz")
_META_JSON  = os.path.join(VECTOR_DIR, "meta.json")


# ── Persistence ───────────────────────────────────────────────────────────────

def _save():
    global _vectors, _chunks, _sources
    if _vectors is None or len(_vectors) == 0:
        return
    np.savez_compressed(_INDEX_NPZ, vectors=_vectors)
    with open(_META_JSON, "w") as f:
        json.dump({"chunks": _chunks, "sources": _sources}, f)


def load_index():
    """Load persisted index from disk into memory."""
    global _vectors, _chunks, _sources
    if os.path.isfile(_INDEX_NPZ) and os.path.isfile(_META_JSON):
        try:
            data = np.load(_INDEX_NPZ)
            _vectors = data["vectors"].astype(np.float32)
            with open(_META_JSON) as f:
                meta = json.load(f)
            _chunks  = meta["chunks"]
            _sources = meta["sources"]
            print(f"[Retriever] Loaded {len(_chunks)} chunks from index ✓")
        except Exception as e:
            print(f"[Retriever] Failed to load index: {e}")
            _reset()
    else:
        _reset()


def _reset():
    global _vectors, _chunks, _sources
    _chunks  = []
    _sources = []
    _vectors = np.zeros((0, EMBED_DIM), dtype=np.float32)


# ── Indexing ──────────────────────────────────────────────────────────────────

def add_chunks(chunks: list, source_name: str):
    """
    Embed and add a list of text chunks from a named source.
    Appends to any existing index.
    """
    global _vectors, _chunks, _sources

    if not chunks:
        return

    print(f"[Retriever] Embedding {len(chunks)} chunks from '{source_name}' …")
    new_vecs = embed_texts(chunks)

    new_sources = [f"{source_name}:{i}" for i in range(len(chunks))]

    _chunks.extend(chunks)
    _sources.extend(new_sources)

    if _vectors is None or len(_vectors) == 0:
        _vectors = new_vecs
    else:
        _vectors = np.vstack([_vectors, new_vecs])

    _save()
    print(f"[Retriever] Index now has {len(_chunks)} total chunks ✓")


def remove_source(source_name: str):
    """Remove all chunks belonging to a source file."""
    global _vectors, _chunks, _sources
    keep = [i for i, s in enumerate(_sources) if not s.startswith(source_name + ":")]
    if len(keep) == len(_chunks):
        return  # nothing to remove

    _chunks  = [_chunks[i]  for i in keep]
    _sources = [_sources[i] for i in keep]
    _vectors = _vectors[keep] if len(keep) > 0 else np.zeros((0, EMBED_DIM), dtype=np.float32)
    _save()
    print(f"[Retriever] Removed chunks for '{source_name}'")


def clear_index():
    """Wipe the entire index."""
    _reset()
    for f in [_INDEX_NPZ, _META_JSON]:
        if os.path.isfile(f):
            os.remove(f)
    print("[Retriever] Index cleared")


def chunk_count() -> int:
    return len(_chunks)


# ── Retrieval ─────────────────────────────────────────────────────────────────

def _cosine_similarity(query_vec: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Vectorised cosine similarity between a 1-D query and a 2-D matrix."""
    q = query_vec / (np.linalg.norm(query_vec) + 1e-10)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-10
    normed = matrix / norms
    return normed @ q


def retrieve(query: str, top_k: int = TOP_K_RESULTS) -> list:
    """
    Retrieve the top-k most relevant chunks for a query.
    Returns list of dicts: {text, source, score}.
    """
    if _vectors is None or len(_vectors) == 0 or len(_chunks) == 0:
        return []

    q_vec = embed_query(query)
    scores = _cosine_similarity(q_vec, _vectors)
    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []
    for idx in top_indices:
        results.append({
            "text":   _chunks[idx],
            "source": _sources[idx],
            "score":  float(scores[idx]),
        })
    return results


def retrieve_text_only(query: str, top_k: int = TOP_K_RESULTS) -> list:
    """Convenience: return just the text strings."""
    return [r["text"] for r in retrieve(query, top_k)]


def get_all_sources() -> list:
    """Return unique source filenames in the index."""
    seen = set()
    sources = []
    for s in _sources:
        name = s.split(":")[0]
        if name not in seen:
            seen.add(name)
            sources.append(name)
    return sources
