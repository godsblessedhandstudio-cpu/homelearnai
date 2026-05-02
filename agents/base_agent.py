"""
HomeschoolAI — agents/base_agent.py  [NEW FILE]
Base class for all 7 CrewAI-style agents.
Extends the crewAI-main repo's agent concept but runs fully local via llm_engine.
"""
import os
import sys
from abc import ABC, abstractmethod

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.llm_engine import chat, stream_chat
from rag.retriever import retrieve_text_only


class BaseAgent(ABC):
    """
    Base for all HomeschoolAI agents.

    Each agent has:
      - name           : display name
      - role           : one-line role description
      - system_prompt  : full instruction prompt injected before every call
      - use_rag        : whether to pull context from the vector store
    """

    name: str = "BaseAgent"
    role: str = "General assistant"
    system_prompt: str = "You are a helpful assistant."
    use_rag: bool = False

    def run(
        self,
        task: str,
        context: dict | None = None,
        rag_query: str | None = None,
        stream: bool = False,
    ) -> str:
        """
        Execute this agent's task.

        Args:
            task      : The instruction / question for the agent.
            context   : Optional structured context (student info, etc.).
            rag_query : If set, retrieves RAG context for this query.
            stream    : If True, returns a generator instead of a string.

        Returns:
            Generated response string (or generator if stream=True).
        """
        full_task = self._build_task(task, context, rag_query)

        if stream:
            return stream_chat(self.system_prompt, full_task)
        else:
            return chat(self.system_prompt, full_task)

    def _build_task(
        self, task: str, context: dict | None, rag_query: str | None
    ) -> str:
        """Assemble the full task string with context and RAG snippets."""
        parts = []

        # ── Student context block ──
        if context:
            parts.append(self._format_context(context))

        # ── RAG context block ──
        if self.use_rag or rag_query:
            query = rag_query or task
            chunks = retrieve_text_only(query, top_k=4)
            if chunks:
                rag_text = "\n\n".join(
                    f"[Resource excerpt {i+1}]\n{c}" for i, c in enumerate(chunks)
                )
                parts.append(
                    f"Relevant information from uploaded learning materials:\n{rag_text}"
                )

        parts.append(f"Task:\n{task}")
        return "\n\n".join(parts)

    @staticmethod
    def _format_context(context: dict) -> str:
        """Format a student context dict as readable text."""
        lines = ["Student Profile:"]
        if "name"  in context: lines.append(f"  Name  : {context['name']}")
        if "grade" in context: lines.append(f"  Grade : {context['grade']}")
        if "age"   in context: lines.append(f"  Age   : {context['age']}")
        if "notes" in context and context["notes"]:
            lines.append(f"  Notes : {context['notes']}")
        if "learning_profile" in context:
            import json
            profile = context["learning_profile"]
            if isinstance(profile, str):
                try: profile = json.loads(profile)
                except Exception: pass
            if isinstance(profile, dict) and profile:
                for k, v in profile.items():
                    lines.append(f"  {k.title()}: {v}")
        return "\n".join(lines)
