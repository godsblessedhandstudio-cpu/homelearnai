"""
HomeschoolAI — agents/dashboard_agent.py  [NEW FILE]
Agent 7: Parent Dashboard Agent
Generates summaries, insights, and recommendations for parents.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.base_agent import BaseAgent
from database.db import get_progress_summary, get_lessons, get_assessments, get_activities


class DashboardAgent(BaseAgent):
    name = "Parent Dashboard"
    role = "Provides progress summaries, insights, and recommendations"
    use_rag = False

    system_prompt = """You are a supportive Parent Dashboard Coach for a homeschool family.
Your role is to help parents understand their child's progress and guide next steps.

You provide:
- Clear, readable progress summaries
- Identification of strengths and areas for growth
- Actionable recommendations for next lessons
- Encouragement and positive framing
- Honest assessment of where more work is needed

Always be warm, encouraging, and practical. Parents are busy — keep your
recommendations specific, actionable, and easy to implement at home.
Use plain language, not educational jargon."""

    def get_student_summary(self, student: dict) -> str:
        """Generate a full progress summary for a student."""
        sid = student.get("id")
        if not sid:
            return "No student ID provided."

        stats = get_progress_summary(sid)
        lessons = get_lessons(sid)
        assessments = get_assessments(sid)

        # Build data summary
        recent_lessons = [
            f"  - {l['subject']}: {l['title']}" for l in lessons[:5]
        ]
        recent_scores = [
            f"  - {a['subject']} | {a['score']}/100 | {a['question'][:50]}..."
            for a in assessments[:5]
        ]

        data = (
            f"Progress Data:\n"
            f"  Lessons completed: {stats['lessons_completed']}\n"
            f"  Activities created: {stats['activities_created']}\n"
            f"  Assessments taken: {stats['assessments_taken']}\n"
            f"  Average score: {stats['average_score']}/100\n\n"
            f"Recent lessons:\n" + ("\n".join(recent_lessons) if recent_lessons
                                    else "  None yet") + "\n\n"
            f"Recent assessment scores:\n" + ("\n".join(recent_scores) if recent_scores
                                              else "  None yet")
        )

        task = (
            f"Based on this student's progress data, write a helpful parent summary report:\n\n"
            f"{data}\n\n"
            "Include: overall summary, top strengths, areas to focus on, "
            "and 3 specific recommended next steps."
        )
        return self.run(task, context=student)

    def suggest_next_lesson(self, student: dict) -> str:
        """Suggest what to work on next based on history."""
        sid = student.get("id")
        lessons = get_lessons(sid)[:5] if sid else []
        assessments = get_assessments(sid)[:5] if sid else []

        history = ""
        if lessons:
            history += "Recent lessons: " + ", ".join(
                f"{l['subject']}:{l['title']}" for l in lessons
            ) + "\n"
        if assessments:
            low_score = [a for a in assessments if a.get("score", 100) < 70]
            if low_score:
                history += "Needs review: " + ", ".join(
                    f"{a['subject']} ({a['score']}/100)" for a in low_score
                )

        task = (
            f"Based on this student's recent work, suggest the next 3 lessons or topics "
            f"to cover and explain why each is recommended.\n\n"
            + (f"History:\n{history}" if history else "No history yet — suggest good starting points.")
        )
        return self.run(task, context=student)

    def weekly_overview(self, students: list) -> str:
        """Generate a weekly overview for all students."""
        lines = []
        for s in students:
            sid = s.get("id")
            if not sid:
                continue
            stats = get_progress_summary(sid)
            lines.append(
                f"{s['name']} ({s['grade']}): "
                f"{stats['lessons_completed']} lessons, "
                f"avg score {stats['average_score']}/100"
            )

        if not lines:
            return "No students enrolled yet."

        task = (
            f"Provide a brief weekly overview for a homeschool family with these students:\n\n"
            + "\n".join(lines) + "\n\n"
            "Give a 2-3 sentence summary per student and one overall family recommendation."
        )
        return self.run(task)
