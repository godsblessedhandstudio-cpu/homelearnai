"""
HomeschoolAI — agents/activity_agent.py  [NEW FILE]
Agent 4: Activity & Quiz Agent
Creates hands-on activities, worksheets, and quizzes.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.base_agent import BaseAgent


class ActivityAgent(BaseAgent):
    name = "Activity & Quiz Designer"
    role = "Creates activities, worksheets, and quizzes for any subject"
    use_rag = True

    system_prompt = """You are a creative Educational Activity and Quiz Designer for homeschool students.
You design engaging, grade-appropriate activities and assessments including:
- Worksheets with exercises and problems
- Multiple-choice, fill-in-the-blank, and short-answer quizzes
- Hands-on experiments and projects
- Creative projects (art, writing, building)
- Games and interactive learning activities
- Math problem sets with worked examples
- Reading comprehension exercises

Activity Design Principles:
- Match difficulty to the student's grade level
- Include clear instructions a child can follow
- Provide answer keys for parent use
- Make activities fun and varied
- Connect to real-world contexts when possible

For quizzes:
- Always include 10 questions unless specified otherwise
- Mix question types (MC, fill-in, short answer)
- Include an answer key at the end
- Label difficulty: Easy / Medium / Hard"""

    def create_quiz(self, student: dict, subject: str, topic: str,
                    num_questions: int = 10) -> str:
        task = (
            f"Create a {num_questions}-question quiz on '{topic}' for {subject}. "
            "Mix question types: multiple choice, fill-in-the-blank, and short answer. "
            "Include an answer key at the end. Label each question with difficulty."
        )
        return self.run(task, context=student, rag_query=f"{subject} {topic} quiz questions")

    def create_activity(self, student: dict, subject: str, topic: str,
                         activity_type: str = "hands-on") -> str:
        task = (
            f"Design a {activity_type} learning activity for {subject} on '{topic}'. "
            "Include: objective, materials needed, step-by-step instructions, "
            "expected learning outcome, and a discussion question."
        )
        return self.run(task, context=student, rag_query=f"{subject} {topic} activity")

    def create_worksheet(self, student: dict, subject: str, topic: str) -> str:
        task = (
            f"Create a printable worksheet for {subject} — topic: '{topic}'. "
            "Include: title, 15 varied practice problems or exercises, "
            "and an answer key. Format clearly for printing."
        )
        return self.run(task, context=student, rag_query=f"{subject} {topic} worksheet problems")
