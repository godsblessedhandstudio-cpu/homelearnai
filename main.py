#!/usr/bin/env python3
"""
HomeschoolAI — main.py  [NEW FILE]
Application entry point.

Usage:
    python3 main.py

Requirements: See requirements.txt  |  Run setup.sh once before first launch.
"""
import sys
import os

# ── Add project root to path ──────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# ── Bootstrap ─────────────────────────────────────────────────────────────────
from database.db   import init_db
from rag.retriever import load_index

def bootstrap():
    """One-time setup tasks run before UI launches."""
    print("=" * 60)
    print("  HomeschoolAI — 100% Local Homeschooling Assistant")
    print("  Powered by Phi-3 Mini 4K + llama.cpp (Apple Silicon)")
    print("=" * 60)

    # Initialise SQLite database
    init_db()

    # Load persisted vector index into memory
    load_index()

    # Verify model status
    from config import CHAT_MODEL_PATH, HF_REPO_ID
    if CHAT_MODEL_PATH:
        print(f"[Model] Found local GGUF:\n  {CHAT_MODEL_PATH}")
    else:
        print(
            f"[Model] No local GGUF found.\n"
            f"  Will download from HuggingFace on first inference:\n"
            f"  {HF_REPO_ID}  (~4 GB, cached after first run)"
        )
    print()


# ── Launch ─────────────────────────────────────────────────────────────────────
def main():
    bootstrap()

    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui     import QFont
    from PyQt6.QtCore    import Qt

    app = QApplication(sys.argv)
    app.setApplicationName("HomeschoolAI")
    app.setOrganizationName("CedrickAppDeveloper")

    # High-DPI support handled automatically in Qt6

    # Default font — use system font on macOS
    font = QFont("Helvetica Neue", 13)
    app.setFont(font)

    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
