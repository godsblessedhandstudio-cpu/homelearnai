"""
HomeschoolAI — rag/embedder.py  [NEW FILE]
Local embedding engine using nomic-embed-text v1.5 Q4_K_M via llama-cpp-python.
Falls back to TF-IDF (scikit-learn) if the embed model is not available.
"""
import os
import sys
import numpy as np
from typing import Union

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import EMBED_MODEL_PATH, EMBED_N_CTX, EMBED_DIM

_embed_llm = None          # lazy-loaded Llama embed instance
_tfidf_vec = None          # fallback TF-IDF vectorizer
_use_tfidf = False         # set True if nomic model unavailable


def _load_embed_model():
    """Load nomic-embed-text via llama-cpp-python (lazy, called once)."""
    global _embed_llm, _use_tfidf
    if _embed_llm is not None:
        return

    if not os.path.isfile(EMBED_MODEL_PATH):
        print(f"[Embedder] nomic-embed-text not found → falling back to TF-IDF")
        _use_tfidf = True
        return

    try:
        from llama_cpp import Llama
        print(f"[Embedder] Loading nomic-embed-text …")
        _embed_llm = Llama(
            model_path=EMBED_MODEL_PATH,
            embedding=True,
            n_ctx=EMBED_N_CTX,
            n_threads=4,
            n_gpu_layers=1,          # Metal acceleration on Apple Silicon
            verbose=False,
        )
        print("[Embedder] nomic-embed-text ready ✓")
    except Exception as e:
        print(f"[Embedder] llama_cpp load failed ({e}) → TF-IDF fallback")
        _use_tfidf = True


def embed_texts(texts: list) -> np.ndarray:
    """
    Embed a list of strings.
    Returns float32 ndarray of shape (N, dim).
    """
    _load_embed_model()

    if _use_tfidf:
        return _tfidf_embed(texts)

    vectors = []
    for text in texts:
        try:
            vec = _embed_llm.embed(text)
            if isinstance(vec[0], list):
                vec = vec[0]          # Some versions nest the result
            vectors.append(np.array(vec, dtype=np.float32))
        except Exception as e:
            print(f"[Embedder] embed error: {e}")
            vectors.append(np.zeros(EMBED_DIM, dtype=np.float32))

    return np.vstack(vectors) if vectors else np.zeros((0, EMBED_DIM), dtype=np.float32)


def embed_query(text: str) -> np.ndarray:
    """Embed a single query string → 1-D float32 array."""
    result = embed_texts([text])
    return result[0] if len(result) else np.zeros(EMBED_DIM, dtype=np.float32)


# ── TF-IDF fallback ───────────────────────────────────────────────────────────

_tfidf_corpus: list = []
_tfidf_matrix = None


def _tfidf_embed(texts: list) -> np.ndarray:
    """Simple TF-IDF based dense-ish embedding via sklearn."""
    global _tfidf_vec, _tfidf_corpus, _tfidf_matrix
    from sklearn.feature_extraction.text import TfidfVectorizer

    if _tfidf_vec is None:
        _tfidf_vec = TfidfVectorizer(
            max_features=768,
            sublinear_tf=True,
            strip_accents="unicode",
            analyzer="word",
            ngram_range=(1, 2),
        )
        # Fit on current texts
        _tfidf_vec.fit(texts)

    mat = _tfidf_vec.transform(texts).toarray().astype(np.float32)
    # Pad or truncate to EMBED_DIM
    if mat.shape[1] < EMBED_DIM:
        pad = np.zeros((mat.shape[0], EMBED_DIM - mat.shape[1]), dtype=np.float32)
        mat = np.hstack([mat, pad])
    else:
        mat = mat[:, :EMBED_DIM]
    return mat


def get_embedding_dim() -> int:
    """Return the actual embedding dimension in use."""
    _load_embed_model()
    return EMBED_DIM


def is_tfidf_mode() -> bool:
    _load_embed_model()
    return _use_tfidf
