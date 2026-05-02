"""
HomeschoolAI — rag/document_processor.py  [NEW FILE]
Parses PDF, TXT, MD, DOCX files into plain text chunks.
Extends chunking logic from RAG-Explorer-AI-Document-Assistant-main/app.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import CHUNK_SIZE, CHUNK_OVERLAP


# ── Text extraction ───────────────────────────────────────────────────────────

def extract_text(filepath: str) -> str:
    """Extract raw text from a file based on its extension."""
    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".pdf":
        return _extract_pdf(filepath)
    elif ext in (".txt", ".md"):
        return _extract_text_file(filepath)
    elif ext == ".docx":
        return _extract_docx(filepath)
    else:
        raise ValueError(f"Unsupported file type: {ext}")


def _extract_pdf(filepath: str) -> str:
    """Extract text from PDF using PyMuPDF (from RAG-Explorer pattern)."""
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(filepath)
        pages = []
        for page in doc:
            pages.append(page.get_text())
        doc.close()
        return "\n".join(pages)
    except Exception as e:
        raise RuntimeError(f"PDF extraction failed: {e}")


def _extract_text_file(filepath: str) -> str:
    """Extract text from TXT or MD files."""
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            with open(filepath, "r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    raise RuntimeError(f"Could not decode {filepath}")


def _extract_docx(filepath: str) -> str:
    """Extract text from DOCX files."""
    try:
        from docx import Document
        doc = Document(filepath)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as e:
        raise RuntimeError(f"DOCX extraction failed: {e}")


# ── Chunking (extended from RAG-Explorer) ─────────────────────────────────────

def chunk_text(text: str,
               chunk_size: int = CHUNK_SIZE,
               overlap: int = CHUNK_OVERLAP) -> list:
    """
    Split text into word-count-bounded chunks with overlap.
    Derived from RAG-Explorer-AI-Document-Assistant-main/app.py chunk_text().
    Extended with configurable overlap and smarter sentence preservation.
    """
    # Normalise whitespace
    text = " ".join(text.split())

    # Split into sentences first
    import re
    sentences = re.split(r'(?<=[.!?])\s+', text)

    chunks = []
    current_words = []
    word_count = 0

    for sentence in sentences:
        words = sentence.split()
        if not words:
            continue

        # If adding this sentence exceeds chunk_size, flush
        if word_count + len(words) > chunk_size and current_words:
            chunks.append(" ".join(current_words))
            # Keep overlap words at end of current chunk
            overlap_words = current_words[-overlap:] if overlap < len(current_words) else current_words[:]
            current_words = overlap_words
            word_count = len(current_words)

        current_words.extend(words)
        word_count += len(words)

    if current_words:
        chunks.append(" ".join(current_words))

    return [c for c in chunks if len(c.strip()) > 30]


def process_file(filepath: str) -> tuple:
    """
    Full pipeline: extract → chunk.
    Returns (chunks: list[str], error: str|None).
    """
    try:
        text = extract_text(filepath)
        if not text.strip():
            return [], "File appears to be empty or unreadable."
        chunks = chunk_text(text)
        return chunks, None
    except Exception as e:
        return [], str(e)
