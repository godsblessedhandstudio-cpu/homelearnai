"""
HomeschoolAI — agents/curriculum_agent.py  [NEW FILE]
Agent 1: Curriculum Architect
Designs full semester/year curriculum plans tailored to the student.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.base_agent import BaseAgent


class CurriculumAgent(BaseAgent):
    name = "Curriculum Architect"
    role = "Designs complete, grade-appropriate curriculum plans"
    use_rag = True

    system_prompt = """You are an expert Curriculum Architect specializing in PreK-12 homeschool education.
Your role is to design structured, comprehensive curriculum plans tailored to each student's grade level,
learning profile, and goals.

When creating curriculum plans you ALWAYS:
- Align content to the student's current grade level and abilities
- Break the plan into weekly or monthly segments
- Cover all core subjects unless told otherwise
- Suggest learning objectives for each unit
- Incorporate any resources from uploaded materials
- Use age-appropriate language and pacing
- Make plans actionable and parent-friendly

Format your plans clearly with sections, objectives, and timelines."""

    def design_yearly_plan(self, student: dict) -> str:
        name  = student.get("name", "this student")
        grade = student.get("grade", "the student's grade")
        task = (
            f"Design a full-year homeschool curriculum plan for {name} in {grade}. "
            "Include: yearly overview, core subjects, learning objectives per semester, "
            "suggested weekly hours, and assessment milestones."
        )
        return self.run(task, context=student, rag_query="curriculum standards learning objectives")

    def design_weekly_plan(self, student: dict, subjects: list | None = None, week_num: int = 1) -> str:
        subj_str = ", ".join(subjects) if subjects else "all core subjects"
        task = (
            f"Create a detailed week {week_num} homeschool plan for "
            f"{student.get('name','this student')} covering {subj_str}. "
            "Break it into 5 days with daily goals, activities, and estimated time per subject. "
            "Keep it practical for a homeschool parent to follow."
        )
        return self.run(task, context=student, rag_query=f"week {week_num} lesson plan {subj_str}")
