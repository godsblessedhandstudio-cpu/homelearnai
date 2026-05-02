"""
HomeschoolAI — agents/orchestrator.py  [NEW FILE]
CrewAI-style orchestrator — routes user messages to the right agent.
Extends the crewAI-main repo's crew orchestration pattern but runs 100% locally.
"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.curriculum_agent    import CurriculumAgent
from agents.lesson_planner      import LessonPlannerAgent
from agents.content_generator   import ContentGeneratorAgent
from agents.activity_agent      import ActivityAgent
from agents.assessment_agent    import AssessmentAgent
from agents.resource_agent      import ResourceAgent
from agents.dashboard_agent     import DashboardAgent
from agents.llm_engine          import chat, stream_chat
from database.db                import (
    get_all_students, save_lesson, save_activity,
    save_assessment, save_message, get_chat_history,
)

# ── Singleton agent instances ─────────────────────────────────────────────────
_curriculum = CurriculumAgent()
_planner    = LessonPlannerAgent()
_content    = ContentGeneratorAgent()
_activity   = ActivityAgent()
_assessment = AssessmentAgent()
_resource   = ResourceAgent()
_dashboard  = DashboardAgent()


# ── Intent detection ──────────────────────────────────────────────────────────

_INTENT_PATTERNS = {
    "weekly_plan":  r"week(ly)?\s*plan|plan.*week|week.*schedul",
    "yearly_plan":  r"year(ly)?\s*(plan|curriculum)|annual.*plan",
    "lesson":       r"(create|make|generate|write)\b.{0,30}\b(lesson|class|teach)",
    "activity":     r"(create|make|generate)\b.{0,30}\b(activity|exercise|game|project)",
    "quiz":         r"(create|make|generate)\b.{0,30}\b(quiz|test|exam|assessment|question)",
    "worksheet":    r"worksheet|practice\s*sheet",
    "assess":       r"(assess|grade|score|check|evaluate|mark)\b.{0,20}\b(answer|work|response)",
    "progress":     r"progress|report|how.*doing|performance|summary",
    "explain":      r"explain\b|what\s+is\b|describe\b|tell\s*me\s*about|how\s*does",
    "reading":      r"reading\s*passage|write.*passage|passage\s*about",
    "vocabulary":   r"vocab(ulary)?|word\s*list|\bterms\b|definitions",
    "resources":    r"(from|using|based\s*on)\s*(the\s*)?(upload|resource|file|document|pdf|material)",
    "suggest":      r"suggest|recommend|what\s*(should|next)|next\s*(lesson|topic|step)",
    "next_week":    r"next\s*week|upcoming",
}


def detect_intent(message: str) -> str:
    msg = message.lower()
    for intent, pattern in _INTENT_PATTERNS.items():
        if re.search(pattern, msg):
            return intent
    return "general"


def extract_student(message: str, students: list) -> dict | None:
    """Find which student is referenced in the message."""
    msg = message.lower()
    for s in students:
        if s["name"].lower() in msg:
            return s
    # Default to first student if only one enrolled
    if len(students) == 1:
        return students[0]
    return None


def extract_subject(message: str) -> str:
    subjects = {
        "math":      ["math", "algebra", "geometry", "arithmetic", "calculus"],
        "science":   ["science", "biology", "chemistry", "physics", "earth science"],
        "history":   ["history", "social studies", "geography", "civics"],
        "english":   ["english", "reading", "writing", "language arts", "grammar", "literature"],
        "art":       ["art", "drawing", "painting", "craft"],
        "music":     ["music", "singing", "instrument"],
        "pe":        ["pe", "physical education", "exercise", "sports"],
        "coding":    ["coding", "programming", "computer science"],
    }
    msg = message.lower()
    for canonical, keywords in subjects.items():
        for kw in keywords:
            if kw in msg:
                return canonical.title()
    return "General"


def extract_topic(message: str) -> str:
    """Extract a topic phrase from the message using simple heuristics."""
    # Remove common filler words
    clean = re.sub(
        r"\b(create|make|generate|write|for|a|an|the|lesson|quiz|activity|plan|week|"
        r"worksheet|explain|about|on|topic|subject|grade)\b",
        "", message.lower()
    )
    # Remove student names
    students = get_all_students()
    for s in students:
        clean = clean.replace(s["name"].lower(), "")
    # Clean up and return first meaningful phrase
    topic = re.sub(r'\s+', ' ', clean).strip()
    return topic[:80] if topic else "the current topic"


# ── Main routing function ─────────────────────────────────────────────────────

def route(message: str, active_student: dict | None = None) -> tuple:
    """
    Route a user message to the appropriate agent.

    Args:
        message        : User's chat message.
        active_student : Currently selected student (if any).

    Returns:
        (response: str, agent_name: str, saved_to_db: bool)
    """
    students = get_all_students()
    student  = active_student or extract_student(message, students)
    intent   = detect_intent(message)
    subject  = extract_subject(message)
    topic    = extract_topic(message)

    response    = ""
    agent_name  = "General"
    saved_to_db = False

    # ── No student needed ────────────────────────────────────────────────────
    if intent == "progress":
        if student:
            response = _dashboard.get_student_summary(student)
            agent_name = _dashboard.name
        else:
            response = _dashboard.weekly_overview(students)
            agent_name = _dashboard.name

    elif intent == "suggest" or intent == "next_week":
        if student:
            response = _dashboard.suggest_next_lesson(student)
        else:
            response = "Please select a student first or mention their name."
        agent_name = _dashboard.name

    elif intent == "resources":
        response = _resource.answer_from_resources(message, student)
        agent_name = _resource.name

    # ── Student-required intents ─────────────────────────────────────────────
    elif not student and intent not in ("general", "explain", "vocabulary", "reading"):
        response = (
            "I need to know which student you're asking about. "
            f"Enrolled students: {', '.join(s['name'] for s in students) or 'none yet'}. "
            "Please mention the student's name or add a student first."
        )
        agent_name = "System"

    elif intent == "weekly_plan":
        response = _curriculum.design_weekly_plan(student, week_num=1)
        save_lesson(student["id"], "All Subjects", "Weekly Plan",
                    response, "Week 1")
        saved_to_db = True
        agent_name = _curriculum.name

    elif intent == "yearly_plan":
        response = _curriculum.design_yearly_plan(student)
        save_lesson(student["id"], "All Subjects", "Yearly Curriculum Plan",
                    response, "Full Year")
        saved_to_db = True
        agent_name = _curriculum.name

    elif intent == "lesson":
        response = _planner.create_lesson(student, subject, topic)
        save_lesson(student["id"], subject, f"Lesson: {topic}", response)
        saved_to_db = True
        agent_name = _planner.name

    elif intent == "quiz":
        response = _activity.create_quiz(student, subject, topic)
        save_activity(student["id"], subject, f"Quiz: {topic}", response, "quiz")
        saved_to_db = True
        agent_name = _activity.name

    elif intent == "activity":
        response = _activity.create_activity(student, subject, topic)
        save_activity(student["id"], subject, f"Activity: {topic}", response)
        saved_to_db = True
        agent_name = _activity.name

    elif intent == "worksheet":
        response = _activity.create_worksheet(student, subject, topic)
        save_activity(student["id"], subject, f"Worksheet: {topic}", response, "worksheet")
        saved_to_db = True
        agent_name = _activity.name

    elif intent == "assess":
        # Parse "Question: X\nAnswer: Y" format if present
        q_match = re.search(r"question[:\-]\s*(.+?)(?:answer[:\-]|$)",
                            message, re.IGNORECASE | re.DOTALL)
        a_match = re.search(r"answer[:\-]\s*(.+?)$",
                            message, re.IGNORECASE | re.DOTALL)
        question = q_match.group(1).strip() if q_match else topic
        answer   = a_match.group(1).strip() if a_match else message

        result = _assessment.assess_answer(student, subject, question, answer)
        response = result["feedback"]
        save_assessment(
            student["id"], subject, question, answer,
            result["feedback"], result["score"]
        )
        saved_to_db = True
        agent_name = _assessment.name

    elif intent == "explain":
        response = _content.explain_concept(student or {}, subject, topic)
        agent_name = _content.name

    elif intent == "reading":
        response = _content.generate_reading_passage(student or {}, topic)
        agent_name = _content.name

    elif intent == "vocabulary":
        response = _content.generate_vocabulary_list(student or {}, subject, topic)
        agent_name = _content.name

    else:
        # ── General chat fallback ────────────────────────────────────────────
        history = [
            {"role": h["role"], "content": h["content"]}
            for h in get_chat_history(10)
            if h["role"] in ("user", "assistant")
        ]
        response = chat(
            system_prompt=(
                "You are HomeschoolAI, a friendly and knowledgeable homeschool assistant. "
                "Help parents and students with any homeschooling question. "
                "You can create lessons, plans, activities, and answer questions."
            ),
            user_message=message,
            history=history,
        )
        agent_name = "HomeschoolAI"

    return response, agent_name, saved_to_db


# ── Streaming route ───────────────────────────────────────────────────────────

def route_stream(message: str, active_student: dict | None = None):
    """
    Streaming version of route().
    Yields dicts:
      {"type": "meta",   "agent": str, "step": str}          — sent before generation
      {"type": "chunk",  "text": str}                         — token chunks
      {"type": "done",   "agent": str, "saved": bool,
                         "full_response": str}                — final
    """
    students = get_all_students()
    student  = active_student or extract_student(message, students)
    intent   = detect_intent(message)
    subject  = extract_subject(message)
    topic    = extract_topic(message)

    # ── Map intent → agent name + step description ────────────────────────────
    _STEP_LABELS = {
        "weekly_plan":  ("Curriculum Architect", "Designing weekly curriculum plan…"),
        "yearly_plan":  ("Curriculum Architect", "Designing full-year curriculum…"),
        "lesson":       ("Lesson Planner",        "Building lesson plan…"),
        "quiz":         ("Activity & Quiz Designer", "Composing quiz questions…"),
        "activity":     ("Activity & Quiz Designer", "Designing activity…"),
        "worksheet":    ("Activity & Quiz Designer", "Creating worksheet…"),
        "assess":       ("Assessment Coach",      "Evaluating student answer…"),
        "progress":     ("Parent Dashboard",      "Analysing progress data…"),
        "suggest":      ("Parent Dashboard",      "Generating recommendations…"),
        "next_week":    ("Parent Dashboard",      "Planning next week…"),
        "explain":      ("Content Generator",     "Writing explanation…"),
        "reading":      ("Content Generator",     "Writing reading passage…"),
        "vocabulary":   ("Content Generator",     "Building vocabulary list…"),
        "resources":    ("Resource Librarian",    "Searching uploaded materials…"),
        "general":      ("HomeschoolAI",          "Thinking…"),
    }
    agent_name, step_label = _STEP_LABELS.get(intent, ("HomeschoolAI", "Thinking…"))

    # ── Guard: student required ───────────────────────────────────────────────
    if (not student
            and intent not in ("general", "explain", "vocabulary", "reading",
                               "progress", "suggest", "next_week", "resources")):
        names = ", ".join(s["name"] for s in students) or "none yet"
        msg = (
            f"I need to know which student you're asking about. "
            f"Enrolled: {names}. Please mention their name or add a student first."
        )
        yield {"type": "meta",  "agent": "System", "step": "Checking student…"}
        yield {"type": "chunk", "text": msg}
        yield {"type": "done",  "agent": "System", "saved": False, "full_response": msg}
        return

    yield {"type": "meta", "agent": agent_name, "step": step_label}

    # ── Build the full task string without calling LLM ────────────────────────
    def _build(agent_obj, task_str, rag_query=None):
        """Return the assembled task string from base_agent logic."""
        return agent_obj._build_task(task_str, student, rag_query)

    # ── Pick system prompt + task per intent ──────────────────────────────────
    if intent == "weekly_plan":
        name  = (student or {}).get("name", "the student")
        grade = (student or {}).get("grade", "their grade")
        task  = _build(
            _curriculum,
            f"Create a detailed week 1 homeschool plan for {name} covering all core subjects. "
            f"Break it into 5 days with daily goals, activities, and estimated time per subject.",
            f"week 1 lesson plan curriculum"
        )
        system = _curriculum.system_prompt

    elif intent == "yearly_plan":
        name  = (student or {}).get("name", "the student")
        grade = (student or {}).get("grade", "their grade")
        task  = _build(
            _curriculum,
            f"Design a full-year homeschool curriculum plan for {name} in {grade}. "
            "Include yearly overview, core subjects, learning objectives per semester, "
            "suggested weekly hours, and assessment milestones.",
            "curriculum standards learning objectives"
        )
        system = _curriculum.system_prompt

    elif intent == "lesson":
        task  = _build(_planner,
                       f"Create a complete lesson plan on '{topic}' for {subject}. "
                       "Include all standard lesson plan sections.", topic)
        system = _planner.system_prompt

    elif intent == "quiz":
        task  = _build(_activity,
                       f"Create a 10-question quiz on '{topic}' for {subject}. "
                       "Mix question types and include an answer key.", topic)
        system = _activity.system_prompt

    elif intent == "activity":
        task  = _build(_activity,
                       f"Design a hands-on learning activity for {subject} on '{topic}'. "
                       "Include objective, materials, steps, and outcome.", topic)
        system = _activity.system_prompt

    elif intent == "worksheet":
        task  = _build(_activity,
                       f"Create a printable worksheet for {subject} — topic: '{topic}'. "
                       "Include 15 practice problems and an answer key.", topic)
        system = _activity.system_prompt

    elif intent == "assess":
        q_match = re.search(r"question[:\-]\s*(.+?)(?:answer[:\-]|$)",
                            message, re.IGNORECASE | re.DOTALL)
        a_match = re.search(r"answer[:\-]\s*(.+?)$",
                            message, re.IGNORECASE | re.DOTALL)
        question = q_match.group(1).strip() if q_match else topic
        answer   = a_match.group(1).strip() if a_match else message
        task  = (f"Subject: {subject}\nQuestion: {question}\n"
                 f"Student's Answer: {answer}\nPlease assess and provide score + feedback.")
        system = _assessment.system_prompt

    elif intent in ("progress", "suggest", "next_week"):
        sid   = (student or {}).get("id")
        stats = {}
        if sid:
            from database.db import get_progress_summary, get_lessons, get_assessments
            stats   = get_progress_summary(sid)
            lessons = get_lessons(sid)[:5]
            assessments = get_assessments(sid)[:5]
            history = "Lessons: " + ", ".join(
                f"{l['subject']}:{l['title']}" for l in lessons
            )
            if assessments:
                history += "\nScores: " + ", ".join(
                    f"{a['subject']} {a['score']}/100" for a in assessments
                )
        else:
            history = "No specific student selected."
        task   = (f"Based on this student's data:\n{history}\n\n"
                  + ("Generate a full progress report with strengths and recommendations."
                     if intent == "progress"
                     else "Suggest the next 3 lessons to cover and why."))
        system = _dashboard.system_prompt

    elif intent == "explain":
        task   = _build(_content,
                        f"Explain '{topic}' in {subject}. Include definition, examples, and key points.",
                        f"{subject} {topic}")
        system = _content.system_prompt

    elif intent == "reading":
        task   = _build(_content,
                        f"Write a 300-word reading passage about '{topic}' with 5 comprehension questions.",
                        topic)
        system = _content.system_prompt

    elif intent == "vocabulary":
        task   = _build(_content,
                        f"Create a vocabulary list of 10 key terms for {subject} — topic: '{topic}'.",
                        f"{subject} {topic}")
        system = _content.system_prompt

    elif intent == "resources":
        task   = _build(_resource, f"Using uploaded materials, answer: {message}", message)
        system = _resource.system_prompt

    else:
        history = [
            {"role": h["role"], "content": h["content"]}
            for h in get_chat_history(10) if h["role"] in ("user", "assistant")
        ]
        task   = message
        system = ("You are HomeschoolAI, a friendly homeschool assistant. "
                  "Help parents and students with any homeschooling question.")

    # ── Stream tokens ─────────────────────────────────────────────────────────
    full_response = ""
    for chunk in stream_chat(system, task, max_tokens=1024, temperature=0.7):
        full_response += chunk
        yield {"type": "chunk", "text": chunk}

    # ── Save to DB after streaming completes ──────────────────────────────────
    saved      = False
    lesson_id  = None
    auto_mat   = False          # True → UI should auto-generate materials
    try:
        if intent == "weekly_plan" and student:
            lesson_id = save_lesson(student["id"], "All Subjects", "Weekly Plan",
                                    full_response, "Week 1")
            saved = True; auto_mat = True
        elif intent == "yearly_plan" and student:
            lesson_id = save_lesson(student["id"], "All Subjects",
                                    "Yearly Curriculum Plan", full_response, "Full Year")
            saved = True; auto_mat = True
        elif intent == "lesson" and student:
            lesson_id = save_lesson(student["id"], subject,
                                    f"Lesson: {topic}", full_response)
            saved = True; auto_mat = True
        elif intent in ("quiz", "activity", "worksheet") and student:
            save_activity(student["id"], subject,
                          f"{intent.title()}: {topic}", full_response, intent)
            saved = True
        elif intent == "assess" and student:
            score = 0
            for line in full_response.split("\n"):
                if line.lower().startswith("score:"):
                    try: score = int("".join(c for c in line.split(":",1)[1] if c.isdigit())[:3])
                    except: pass
                    break
            save_assessment(student["id"], subject, question, answer,
                            full_response, score)
            saved = True
    except Exception:
        pass

    done_evt = {
        "type": "done", "agent": agent_name,
        "saved": saved, "full_response": full_response,
    }
    # Signal the UI to auto-generate materials for this lesson
    if auto_mat and lesson_id and student:
        done_evt["auto_materials"] = {
            "lesson_id": lesson_id,
            "lesson_content": full_response,
            "subject": subject,
            "topic": topic,
            "student": student,
        }
    yield done_evt
