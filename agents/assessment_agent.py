"""
HomeschoolAI — agents/assessment_agent.py  [NEW FILE]
Agent 5: Assessment Agent
Evaluates student answers, provides feedback, and scores work.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.base_agent import BaseAgent


class AssessmentAgent(BaseAgent):
    name = "Assessment Coach"
    role = "Evaluates student answers and provides constructive feedback"
    use_rag = False  # assessment is answer-specific, not resource-driven

    system_prompt = """You are an expert Homeschool Assessment Coach.
Your role is to evaluate student answers and provide encouraging, constructive feedback.

When assessing a student answer you ALWAYS:
1. READ the question and the student's answer carefully
2. DETERMINE correctness (fully correct / partially correct / incorrect)
3. PROVIDE a score from 0-100
4. GIVE specific, constructive feedback explaining:
   - What was correct (praise the effort)
   - What was incorrect or incomplete
   - The correct answer or approach
   - A tip to remember the concept
5. USE encouraging language appropriate for the student's age
6. SUGGEST one follow-up question or activity if the answer was incorrect

Format your response as:
Score: [0-100]
Feedback: [your detailed feedback]
Correct Answer: [the right answer]
Next Step: [suggestion]

Be encouraging and supportive — this is a homeschool environment."""

    def assess_answer(self, student: dict, subject: str,
                       question: str, student_answer: str) -> dict:
        """
        Assess a student's answer and return structured feedback.
        Returns dict with keys: feedback (str), score (int).
        """
        task = (
            f"Subject: {subject}\n"
            f"Question: {question}\n"
            f"Student's Answer: {student_answer}\n\n"
            "Please assess this answer and provide a score and detailed feedback."
        )
        raw = self.run(task, context=student)

        # Parse score from response
        score = 0
        feedback = raw
        for line in raw.split("\n"):
            if line.lower().startswith("score:"):
                try:
                    score = int("".join(c for c in line.split(":", 1)[1] if c.isdigit())[:3])
                    score = max(0, min(100, score))
                except (ValueError, IndexError):
                    pass
                break

        return {"feedback": feedback, "score": score, "raw": raw}

    def generate_progress_report(self, student: dict, assessments: list) -> str:
        """Generate a narrative progress report from a list of assessment records."""
        if not assessments:
            return "No assessments recorded yet."

        # Summarize recent assessments
        summary_lines = []
        for a in assessments[-10:]:  # last 10
            summary_lines.append(
                f"- {a.get('subject','?')} | Score: {a.get('score',0)} | "
                f"Q: {a.get('question','?')[:60]}..."
            )
        summary = "\n".join(summary_lines)

        task = (
            f"Write a detailed progress report for this student based on recent assessments:\n\n"
            f"{summary}\n\n"
            "Include: overall performance summary, strengths observed, areas needing improvement, "
            "and 3 specific recommendations for the parent."
        )
        return self.run(task, context=student)
