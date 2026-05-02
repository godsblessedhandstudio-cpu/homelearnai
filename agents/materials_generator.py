"""
HomeschoolAI — agents/materials_generator.py  [NEW FILE]
Auto-generates a full material pack from a lesson plan:
  • Worksheet  (15 practice problems)
  • Quiz       (10 questions + answer key)
  • Activity   (hands-on activity with instructions)

All three are saved to the student's record in SQLite.
Streams progress via a callback so the UI can show live updates.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.activity_agent  import ActivityAgent
from agents.llm_engine      import stream_chat
from database.db            import save_activity


_activity_agent = ActivityAgent()


# ── Streaming material generator ──────────────────────────────────────────────

def stream_generate_materials(
    lesson_content: str,
    student: dict,
    subject: str,
    topic: str,
    on_progress=None,      # callable(step: str, pct: int)
    lesson_id: int = None, # link generated materials back to their lesson
):
    """
    Generate worksheet + quiz + activity from a lesson plan.
    Yields dicts:
        {"step": str, "pct": int, "chunk": str, "done": bool,
         "material_type": str, "full_text": str}

    on_progress(step, pct) is called for coarse UI updates.
    """

    def _progress(step, pct):
        if on_progress:
            on_progress(step, pct)

    # ── Shared context injected into every prompt ─────────────────────────────
    context_header = (
        f"Based on the following lesson plan:\n\n"
        f"--- LESSON PLAN ---\n{lesson_content[:1200]}\n--- END ---\n\n"
    )

    materials = [
        {
            "material_type": "Worksheet",
            "step":  "Creating Worksheet…",
            "pct":   10,
            "system": _activity_agent.system_prompt,
            "task":  (
                context_header +
                f"Create a detailed printable worksheet for {subject} on the topic '{topic}'. "
                "Include 15 varied practice problems or exercises that reinforce the lesson. "
                "Format clearly with section headers and an answer key at the end."
            ),
        },
        {
            "material_type": "Quiz",
            "step":  "Building Quiz…",
            "pct":   40,
            "system": _activity_agent.system_prompt,
            "task":  (
                context_header +
                f"Create a 10-question quiz for {subject} on '{topic}'. "
                "Mix multiple-choice, fill-in-the-blank, and short-answer questions. "
                "Include difficulty labels (Easy/Medium/Hard) and a full answer key."
            ),
        },
        {
            "material_type": "Activity",
            "step":  "Designing Activity…",
            "pct":   70,
            "system": _activity_agent.system_prompt,
            "task":  (
                context_header +
                f"Design a hands-on learning activity for {subject} on '{topic}'. "
                "Include: learning objective, list of materials needed, step-by-step instructions, "
                "expected outcomes, a discussion question, and an extension challenge."
            ),
        },
    ]

    results = {}

    for mat in materials:
        mtype  = mat["material_type"]
        _progress(mat["step"], mat["pct"])

        yield {"step": mat["step"], "pct": mat["pct"],
               "chunk": "", "done": False,
               "material_type": mtype, "full_text": ""}

        # Stream tokens
        full_text = ""
        for chunk in stream_chat(
            mat["system"], mat["task"],
            max_tokens=1500, temperature=0.65
        ):
            full_text += chunk
            yield {"step": mat["step"], "pct": mat["pct"],
                   "chunk": chunk, "done": False,
                   "material_type": mtype, "full_text": full_text}

        # Save to DB (linked to lesson if lesson_id provided)
        sid = student.get("id")
        if sid:
            save_activity(
                sid, subject,
                f"{mtype}: {topic}", full_text,
                mtype.lower(),
                lesson_id=lesson_id,
            )

        results[mtype] = full_text
        _progress(f"{mtype} complete ✓", mat["pct"] + 25)

    _progress("All materials ready ✓", 100)
    yield {"step": "Done", "pct": 100,
           "chunk": "", "done": True,
           "material_type": "all", "full_text": "",
           "results": results}
