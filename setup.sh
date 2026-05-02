#!/bin/bash
# ============================================================
#  HomeschoolAI — setup.sh
#  One-click setup for macOS Apple Silicon
#  Run once before first launch: bash setup.sh
# ============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo "============================================================"
echo "  HomeschoolAI Setup — Apple Silicon (M1/M2/M3)"
echo "============================================================"
echo ""

# ── 1. Python version check ───────────────────────────────────────────────────
PY=$(python3 --version 2>&1)
echo "✓ Python: $PY"

# ── 2. Install Python dependencies ───────────────────────────────────────────
echo ""
echo "► Installing Python dependencies…"
pip3 install --upgrade pip --quiet

# Install llama-cpp-python with Metal GPU acceleration (from PyPI)
echo "  • llama-cpp-python (Metal build)…"
CMAKE_ARGS="-DGGML_METAL=on" pip3 install llama-cpp-python --quiet 2>/dev/null || \
  pip3 install llama-cpp-python --quiet

# Install remaining deps
pip3 install PyMuPDF python-docx numpy scikit-learn PyQt6 reportlab huggingface-hub \
     --quiet

echo "✓ Dependencies installed"

# ── 3. Locate / download Mistral 7B ──────────────────────────────────────────
echo ""
echo "► Checking for Mistral 7B GGUF model…"

MODELS_DIR="$SCRIPT_DIR/models"
GGUF_NAME="mistral-7b-instruct-v0.2.Q4_K_M.gguf"
DEST="$MODELS_DIR/$GGUF_NAME"

# Search known locations (same order as config.py)
FOUND=""
SEARCH_PATHS=(
  "$DEST"
  "$HOME/Desktop/GITHUB REPO/llama-cpp-python-main/models/$GGUF_NAME"
  "$HOME/Desktop/GITHUB REPO/models/$GGUF_NAME"
  "$HOME/Desktop/CEDRICKAPPDEVELOPER PROJECTS/LLOYDAPPDEV/models/$GGUF_NAME"
  "$HOME/Documents/Claude/Projects/APP DEVELOPER/lloydappdev/models/$GGUF_NAME"
)

for P in "${SEARCH_PATHS[@]}"; do
  if [ -f "$P" ] && [ "$(wc -c < "$P")" -gt 1000000 ]; then
    FOUND="$P"
    break
  fi
done

if [ -n "$FOUND" ]; then
  echo "✓ Model found: $FOUND"
  if [ "$FOUND" != "$DEST" ]; then
    echo "  Copying to models/ folder…"
    cp "$FOUND" "$DEST"
    echo "  ✓ Copied to $DEST"
  fi
else
  echo ""
  echo "  ⚠  Mistral 7B not found locally."
  echo "  You have two options:"
  echo ""
  echo "  OPTION A (recommended): Download directly with wget"
  echo "  ─────────────────────────────────────────────────────────"
  echo "  wget -P \"$MODELS_DIR\" \\"
  echo "    'https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf'"
  echo ""
  echo "  OPTION B: Place any Mistral GGUF in:"
  echo "  $MODELS_DIR/"
  echo ""
  echo "  OPTION C: Run the app anyway — it will auto-download"
  echo "  via Llama.from_pretrained() on first chat (~4 GB)"
  echo ""
  read -p "  Download now? (y/n): " DOWNLOAD
  if [[ "$DOWNLOAD" =~ ^[Yy]$ ]]; then
    echo "  Downloading Mistral 7B Q4_K_M (~4 GB)…"
    mkdir -p "$MODELS_DIR"
    if command -v wget &>/dev/null; then
      wget -c -P "$MODELS_DIR" \
        "https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/$GGUF_NAME"
    else
      curl -L --progress-bar -o "$DEST" \
        "https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/$GGUF_NAME"
    fi
    echo "  ✓ Downloaded: $DEST"
  else
    echo "  Skipped. The app will download on first use."
  fi
fi

# ── 4. Initialise database ────────────────────────────────────────────────────
echo ""
echo "► Initialising database…"
python3 -c "
import sys; sys.path.insert(0,'$SCRIPT_DIR')
from database.db import init_db
init_db()
print('  ✓ Database ready')
"

# ── 5. Load RAG index ─────────────────────────────────────────────────────────
echo "► Loading RAG index…"
python3 -c "
import sys; sys.path.insert(0,'$SCRIPT_DIR')
from rag.retriever import load_index
load_index()
print('  ✓ RAG index ready')
"

# ── 6. Quick smoke test ───────────────────────────────────────────────────────
echo ""
echo "► Running smoke test…"
python3 -c "
import sys; sys.path.insert(0,'$SCRIPT_DIR')
from PyQt6.QtWidgets import QApplication
app = QApplication(sys.argv)
print('  ✓ PyQt6 OK')
from llama_cpp import Llama
print('  ✓ llama_cpp OK')
import fitz
print('  ✓ PyMuPDF OK')
import numpy as np
print('  ✓ numpy OK')
from database.db import init_db; init_db()
print('  ✓ database OK')
print()
print('All checks passed!')
"

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo "============================================================"
echo "  ✅  Setup complete!"
echo ""
echo "  To launch HomeschoolAI:"
echo "  python3 $SCRIPT_DIR/main.py"
echo "============================================================"
echo ""
