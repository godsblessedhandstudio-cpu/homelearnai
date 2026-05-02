"""
HomeschoolAI — agents/resource_agent.py  [NEW FILE]
Agent 6: Resource Integration Agent
Indexes uploaded files and answers questions grounded in those materials.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.base_agent import BaseAgent
from rag.document_processor import process_file
from rag.retriever import add_chunks, remove_source, get_all_sources, chunk_count
from database.db import register_resource, delete_resource_record, get_all_resources
from config import RESOURCES_DIR


class ResourceAgent(BaseAgent):
    name = "Resource Librarian"
    role = "Indexes uploaded materials and answers questions from them"
    use_rag = True

    system_prompt = """You are a knowledgeable Resource Librarian for a homeschool family.
You have access to uploaded educational materials and can:
- Answer questions based on the content of those materials
- Summarize documents or chapters
- Identify key topics and concepts in uploaded files
- Connect material content to curriculum topics
- Extract key vocabulary, facts, and concepts

Always ground your answers in the uploaded materials when available.
Clearly indicate when you are drawing from uploaded resources vs. your own knowledge.
If the materials don't contain enough information, say so honestly."""

    # ── File indexing ─────────────────────────────────────────────────────────

    def index_file(self, filepath: str) -> dict:
        """
        Process and index a file into the RAG vector store.
        Returns {'success': bool, 'chunks': int, 'error': str|None}.
        """
        filename = os.path.basename(filepath)
        ext = os.path.splitext(filename)[1].lower()
        supported = {".pdf", ".txt", ".md", ".docx"}

        if ext not in supported:
            return {"success": False, "chunks": 0,
                    "error": f"Unsupported file type: {ext}"}

        # Copy to resources folder if not already there
        dest_path = os.path.join(RESOURCES_DIR, filename)
        if os.path.abspath(filepath) != os.path.abspath(dest_path):
            import shutil
            shutil.copy2(filepath, dest_path)

        chunks, error = process_file(dest_path)
        if error:
            return {"success": False, "chunks": 0, "error": error}

        add_chunks(chunks, filename)
        register_resource(filename, dest_path, ext.lstrip("."), len(chunks))

        return {"success": True, "chunks": len(chunks), "error": None}

    def remove_file(self, filename: str):
        """Remove a file's chunks from the index and database."""
        remove_source(filename)
        delete_resource_record(filename)
        # Also delete physical file
        path = os.path.join(RESOURCES_DIR, filename)
        if os.path.isfile(path):
            os.remove(path)

    def list_resources(self) -> list:
        return get_all_resources()

    def get_index_stats(self) -> dict:
        return {
            "total_chunks": chunk_count(),
            "sources": get_all_sources(),
        }

    # ── RAG-grounded Q&A ──────────────────────────────────────────────────────

    def answer_from_resources(self, question: str,
                               student: dict | None = None) -> str:
        task = (
            f"Using the uploaded learning materials, answer this question:\n\n{question}\n\n"
            "Base your answer on the resource content. Quote or reference specific sections."
        )
        return self.run(task, context=student, rag_query=question)

    def summarize_resources(self, topic: str = "",
                             student: dict | None = None) -> str:
        query = topic or "main topics key concepts summary"
        task = (
            f"Summarize the key topics and concepts from the uploaded learning materials"
            + (f" related to: {topic}" if topic else "") + ". "
            "Provide a structured summary with main ideas and key facts."
        )
        return self.run(task, context=student, rag_query=query)
