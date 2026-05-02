"""
HomeschoolAI — agents/lesson_planner.py  [NEW FILE]
Agent 2: Lesson Planner
Generates detailed, single-session lesson plans for any subject.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.base_agent import BaseAgent


class LessonPlannerAgent(BaseAgent):
    name = "Lesson Planner"
    role = "Creates structured, engaging single-session lesson plans"
    use_rag = True

    system_prompt = """You are an expert Homeschool Lesson Planner with deep knowledge of PreK-12 pedagogy.
You create detailed, structured lesson plans for individual subjects and grade levels.

Every lesson plan you write includes:
1. Lesson Title and Subject
2. Grade Level and Estimated Duration
3. Learning Objectives (2-4 clear, measurable goals)
4. Materials Needed
5. Lesson Introduction / Hook (engaging opener)
6. Main Instruction (step-by-step teaching content)
7. Guided Practice Activity
8. Independent Practice
9. Wrap-Up / Summary
10. Assessment Check (quick formative assessment)
11. Extension Activities (for advanced students)

Make lessons hands-on, engaging, and practical for home use.
Always tailor content to the student's grade level."""

    def create_lesson(self, student: dict, subject: str, topic: str,
                      duration_mins: int = 45) -> str:
        task = (
            f"Create a complete {duration_mins}-minute lesson plan on '{topic}' "
            f"for the subject: {subject}. "
            "Include all standard lesson plan sections. "
            "Make it engaging and home-friendly."
        )
        return self.run(task, context=student, rag_query=f"{subject} {topic} lesson")

    def create_lesson_from_resource(self, student: dict, subject: str,
                                     resource_topic: str) -> str:
        task = (
            f"Using the uploaded learning materials, create a lesson plan for {subject} "
            f"focused on: {resource_topic}. "
            "Build the lesson around key concepts found in the materials."
        )
        return self.run(task, context=student, rag_query=resource_topic)
