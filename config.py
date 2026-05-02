"""
HomeschoolAI — config.py
Central configuration for the entire application.
All paths, model settings, and tuning constants live here.
"""
import os

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
DATA_DIR      = os.path.join(BASE_DIR, "data")
RESOURCES_DIR = os.path.join(BASE_DIR, "resources")
VECTOR_DIR    = os.path.join(DATA_DIR, "vector_store")
EXPORTS_DIR   = os.path.join(DATA_DIR, "exports")
MODELS_DIR    = os.path.join(BASE_DIR, "models")
DB_PATH       = os.path.join(DATA_DIR, "students.db")

for _d in [DATA_DIR, RESOURCES_DIR, VECTOR_DIR, EXPORTS_DIR, MODELS_DIR]:
    os.makedirs(_d, exist_ok=True)

# ── llama.cpp model paths ─────────────────────────────────────────────────────
# Model: Microsoft Phi-3 Mini 4K Instruct (Q4 quantised, ~2.2 GB)
# Search order — first real file wins; falls back to HuggingFace auto-download.

_GITHUB_REPO    = os.path.expanduser("~/Desktop/GITHUB REPO")
_MODEL_FILENAME = "Phi-3-mini-4k-instruct-q4.gguf"

_CANDIDATE_CHAT_PATHS = [
    # 1. Project models/ folder  (downloaded here by setup)
    os.path.join(MODELS_DIR, _MODEL_FILENAME),
    # 2. GitHub Repo llama-cpp-python models dir
    os.path.join(_GITHUB_REPO, "llama-cpp-python-main", "models", _MODEL_FILENAME),
    os.path.join(_GITHUB_REPO, "models", _MODEL_FILENAME),
    # 3. LLOYDAPPDEV shared models
    os.path.expanduser(
        "~/Desktop/CEDRICKAPPDEVELOPER PROJECTS/LLOYDAPPDEV/models/" + _MODEL_FILENAME
    ),
    # 4. HuggingFace hub cache (auto-downloaded path)
    os.path.expanduser(
        "~/.cache/huggingface/hub/models--microsoft--Phi-3-mini-4k-instruct-gguf"
        "/snapshots/*/Phi-3-mini-4k-instruct-q4.gguf"
    ),
]

# Resolve to first real (non-symlink-broken) path, or None → triggers auto-download
def _find_model(candidates: list) -> str | None:
    import glob as _glob
    for p in candidates:
        # Support glob patterns (for HF cache paths)
        if "*" in p:
            matches = _glob.glob(p)
            for m in matches:
                try:
                    if os.path.isfile(m) and os.path.getsize(m) > 1_000_000:
                        return m
                except OSError:
                    pass
        else:
            try:
                if os.path.isfile(p) and os.path.getsize(p) > 1_000_000:
                    return p
            except OSError:
                pass
    return None

CHAT_MODEL_PATH = _find_model(_CANDIDATE_CHAT_PATHS)

# HuggingFace source used by Llama.from_pretrained() when no local file found
HF_REPO_ID  = "microsoft/Phi-3-mini-4k-instruct-gguf"
HF_FILENAME = "Phi-3-mini-4k-instruct-q4.gguf"

# Embed model: nomic-embed-text v1.5 Q4_K_M (bundled with LM Studio)
EMBED_MODEL_PATH = os.path.expanduser(
    "~/.lmstudio/.internal/bundled-models/nomic-ai/"
    "nomic-embed-text-v1.5-GGUF/nomic-embed-text-v1.5.Q4_K_M.gguf"
)

# ── LLM generation settings ───────────────────────────────────────────────────
N_CTX         = 4096    # context window (tokens)  — Phi-3 Mini 4K supports 4096
N_THREADS     = 6       # CPU threads (tune to your core count; 6 for M-series)
N_GPU_LAYERS  = 1       # Metal GPU offload layers (1 = enable Metal on Apple Silicon)
MAX_TOKENS    = 1024    # max tokens to generate per call
TEMPERATURE   = 0.7

# ── Embeddings ────────────────────────────────────────────────────────────────
EMBED_N_CTX   = 2048
EMBED_DIM     = 768     # nomic-embed-text outputs 768-dim vectors

# ── RAG settings ──────────────────────────────────────────────────────────────
CHUNK_SIZE    = 350     # words per chunk (from RAG-Explorer pattern)
CHUNK_OVERLAP = 50      # overlap between adjacent chunks
TOP_K_RESULTS = 4       # top-k chunks to inject as context

# ── App UI ────────────────────────────────────────────────────────────────────
APP_NAME    = "HomeschoolAI"
APP_VERSION = "1.0.0"
WINDOW_W    = 1300
WINDOW_H    = 840

# ── Curriculum constants ──────────────────────────────────────────────────────
GRADE_LEVELS = [
    "Pre-K (Age 3-4)", "Kindergarten (Age 5)",
    "Grade 1", "Grade 2", "Grade 3", "Grade 4",
    "Grade 5", "Grade 6", "Grade 7", "Grade 8",
    "Grade 9", "Grade 10", "Grade 11", "Grade 12",
]

SUBJECTS = [
    "Mathematics", "Reading & Language Arts", "Writing",
    "Science", "Social Studies / History", "Art",
    "Music", "Physical Education", "Foreign Language",
    "Computer Science", "Life Skills",
]
