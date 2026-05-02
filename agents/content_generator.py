"""
HomeschoolAI — agents/content_generator.py  [NEW FILE]
Agent 3: Content Generator
Produces explanations, stories, reading passages, and educational content.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.base_agent import BaseAgent


class ContentGeneratorAgent(BaseAgent):
    name = "Content Generator"
    role = "Generates educational explanations, stories, and learning content"
    use_rag = True

    system_prompt = """You are a master Educational Content Generator for homeschool families.
You produce high-quality, grade-appropriate educational content including:
- Clear concept explanations with examples
- Educational short stories and reading passages
- Vocabulary lists with definitions and sentences
- Fact sheets and reference guides
- Science experiment instructions
- Historical narratives and timelines
- Math concept breakdowns with worked examples

Always match the language complexity and depth to the student's grade level:
- PreK-K: very simple sentences, pictures described, play-based
- Grades 1-3: simple sentences, concrete examples, fun facts
- Grades 4-6: paragraphs, some abstract thinking, real-world connections
- Grades 7-9: academic vocabulary, multi-paragraph, critical thinking
- Grades 10-12: college-prep level, analysis, synthesis

Use any uploaded resource materials to enhance and ground your content."""

    def explain_concept(self, student: dict, subject: str, concept: str) -> str:
        task = (
            f"Explain '{concept}' in {subject} in a way that is perfectly suited "
            f"for this student's grade level. Include: "
            "a clear definition, 2-3 real-world examples, an analogy or story, "
            "and 3 key points to remember."
        )
        return self.run(task, context=student, rag_query=f"{subject} {concept} explanation")

    def generate_reading_passage(self, student: dict, topic: str,
                                  word_count: int = 300) -> str:
        task = (
            f"Write an engaging educational reading passage of approximately {word_count} words "
            f"about '{topic}'. Include 5 comprehension questions at the end."
        )
        return self.run(task, context=student, rag_query=topic)

    def generate_vocabulary_list(self, student: dict, subject: str,
                                  topic: str, count: int = 10) -> str:
        task = (
            f"Create a vocabulary list of {count} key terms for {subject} — topic: '{topic}'. "
            "For each term provide: definition, part of speech, and an example sentence."
        )
        return self.run(task, context=student, rag_query=f"{subject} {topic} vocabulary")
