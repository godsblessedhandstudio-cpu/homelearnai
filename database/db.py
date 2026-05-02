"""
HomeschoolAI — database/db.py  [NEW FILE]
SQLite data layer: students, lessons, assessments, chat history, resources.
"""
import sqlite3
import json
import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DB_PATH


# ─────────────────────────────────────────────────────────────────────────────
def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db():
    """Create all tables on first run."""
    with _conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            name             TEXT    NOT NULL,
            grade            TEXT    NOT NULL,
            age              INTEGER DEFAULT 0,
            learning_profile TEXT    DEFAULT '{}',
            notes            TEXT    DEFAULT '',
            created_at       TEXT    DEFAULT (datetime('now')),
            updated_at       TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS lessons (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            subject    TEXT    NOT NULL,
            title      TEXT    NOT NULL,
            content    TEXT    NOT NULL,
            week_label TEXT,
            created_at TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS activities (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            subject    TEXT    NOT NULL,
            title      TEXT    NOT NULL,
            content    TEXT    NOT NULL,
            activity_type TEXT DEFAULT 'activity',
            created_at TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS assessments (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id     INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            subject        TEXT    NOT NULL,
            question       TEXT    NOT NULL,
            student_answer TEXT    NOT NULL,
            feedback       TEXT    DEFAULT '',
            score          INTEGER DEFAULT 0,
            created_at     TEXT    DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS chat_history (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            role       TEXT NOT NULL,
            content    TEXT NOT NULL,
            agent_used TEXT DEFAULT 'system',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS resources (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            filename    TEXT NOT NULL UNIQUE,
            filepath    TEXT NOT NULL,
            file_type   TEXT NOT NULL,
            chunk_count INTEGER DEFAULT 0,
            indexed     INTEGER DEFAULT 0,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS lesson_progress (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id    INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            lesson_id     INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
            material_type TEXT    NOT NULL DEFAULT 'lesson',
            activity_id   INTEGER,
            status        TEXT    NOT NULL DEFAULT 'in-progress',
            score         INTEGER,
            notes         TEXT    DEFAULT '',
            created_at    TEXT    DEFAULT (datetime('now')),
            updated_at    TEXT    DEFAULT (datetime('now')),
            UNIQUE(lesson_id, material_type)
        );

        CREATE TABLE IF NOT EXISTS calendar_events (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id  INTEGER REFERENCES students(id) ON DELETE CASCADE,
            date        TEXT    NOT NULL,
            title       TEXT    NOT NULL,
            description TEXT    DEFAULT '',
            event_type  TEXT    DEFAULT 'lesson',
            created_at  TEXT    DEFAULT (datetime('now'))
        );
        """)

    # Safe ALTER TABLE migrations for existing DBs
    with _conn() as c:
        cols = {r[1] for r in c.execute("PRAGMA table_info(activities)").fetchall()}
        if "lesson_id" not in cols:
            c.execute("ALTER TABLE activities ADD COLUMN lesson_id INTEGER")

    print(f"[DB] Ready → {DB_PATH}")


# ─── Students ──────────────────────────────────────────────────────────────────

def add_student(name: str, grade: str, age: int = 0,
                learning_profile: dict = None, notes: str = "") -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO students (name,grade,age,learning_profile,notes) VALUES (?,?,?,?,?)",
            (name, grade, age, json.dumps(learning_profile or {}), notes)
        )
        return cur.lastrowid


def get_all_students() -> list:
    with _conn() as c:
        rows = c.execute("SELECT * FROM students ORDER BY name").fetchall()
    return [dict(r) for r in rows]


def get_student(sid: int) -> Optional[dict]:
    with _conn() as c:
        row = c.execute("SELECT * FROM students WHERE id=?", (sid,)).fetchone()
    return dict(row) if row else None


def update_student(sid: int, name: str, grade: str, age: int,
                   learning_profile: dict = None, notes: str = ""):
    with _conn() as c:
        c.execute(
            """UPDATE students SET name=?,grade=?,age=?,learning_profile=?,
               notes=?,updated_at=datetime('now') WHERE id=?""",
            (name, grade, age, json.dumps(learning_profile or {}), notes, sid)
        )


def delete_student(sid: int):
    with _conn() as c:
        c.execute("DELETE FROM students WHERE id=?", (sid,))


# ─── Lessons ───────────────────────────────────────────────────────────────────

def save_lesson(student_id: int, subject: str, title: str,
                content: str, week_label: str = "") -> int:
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO lessons (student_id,subject,title,content,week_label) VALUES (?,?,?,?,?)",
            (student_id, subject, title, content, week_label)
        )
        return cur.lastrowid


def get_lessons(student_id: int) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM lessons WHERE student_id=? ORDER BY created_at DESC",
            (student_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def update_lesson(lesson_id: int, title: str, content: str):
    with _conn() as c:
        c.execute(
            "UPDATE lessons SET title=?, content=? WHERE id=?",
            (title, content, lesson_id)
        )


def delete_lesson(lesson_id: int):
    """Delete a lesson and ALL its linked activities + progress records."""
    with _conn() as c:
        c.execute("DELETE FROM activities     WHERE lesson_id=?", (lesson_id,))
        c.execute("DELETE FROM lesson_progress WHERE lesson_id=?", (lesson_id,))
        c.execute("DELETE FROM lessons         WHERE id=?",        (lesson_id,))


# ─── Activities ────────────────────────────────────────────────────────────────

def save_activity(student_id: int, subject: str, title: str,
                  content: str, activity_type: str = "activity",
                  lesson_id: int = None) -> int:
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO activities
               (student_id,subject,title,content,activity_type,lesson_id)
               VALUES (?,?,?,?,?,?)""",
            (student_id, subject, title, content, activity_type, lesson_id)
        )
        return cur.lastrowid


def update_activity(activity_id: int, title: str, content: str):
    with _conn() as c:
        c.execute(
            "UPDATE activities SET title=?, content=? WHERE id=?",
            (title, content, activity_id)
        )


def delete_activity(activity_id: int):
    with _conn() as c:
        c.execute("DELETE FROM activities WHERE id=?", (activity_id,))


def get_activities(student_id: int) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM activities WHERE student_id=? ORDER BY created_at DESC",
            (student_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_activities_for_lesson(lesson_id: int) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM activities WHERE lesson_id=? ORDER BY activity_type, created_at",
            (lesson_id,)
        ).fetchall()
    return [dict(r) for r in rows]


# ─── Lesson Progress ───────────────────────────────────────────────────────────

PROGRESS_STATUSES = ["in-progress", "done", "needs-re-eval"]


def save_lesson_progress(student_id: int, lesson_id: int,
                         material_type: str = "lesson",
                         activity_id: int = None,
                         status: str = "in-progress",
                         score: int = None,
                         notes: str = "") -> int:
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO lesson_progress
               (student_id,lesson_id,material_type,activity_id,status,score,notes)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(lesson_id,material_type) DO UPDATE SET
                 status=excluded.status, score=excluded.score,
                 notes=excluded.notes, updated_at=datetime('now')""",
            (student_id, lesson_id, material_type, activity_id, status, score, notes)
        )
        return cur.lastrowid


def get_lesson_progress(student_id: int, lesson_id: int = None) -> list:
    with _conn() as c:
        if lesson_id:
            rows = c.execute(
                "SELECT * FROM lesson_progress WHERE student_id=? AND lesson_id=?"
                " ORDER BY material_type",
                (student_id, lesson_id)
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM lesson_progress WHERE student_id=? ORDER BY updated_at DESC",
                (student_id,)
            ).fetchall()
    return [dict(r) for r in rows]


def get_progress_stats(student_id: int) -> dict:
    """Extended stats including lesson_progress statuses."""
    with _conn() as c:
        done  = c.execute(
            "SELECT COUNT(*) FROM lesson_progress WHERE student_id=? AND status='done'",
            (student_id,)
        ).fetchone()[0]
        inprog = c.execute(
            "SELECT COUNT(*) FROM lesson_progress WHERE student_id=? AND status='in-progress'",
            (student_id,)
        ).fetchone()[0]
        reeval = c.execute(
            "SELECT COUNT(*) FROM lesson_progress WHERE student_id=? AND status='needs-re-eval'",
            (student_id,)
        ).fetchone()[0]
        scores = c.execute(
            "SELECT score FROM lesson_progress WHERE student_id=? AND score IS NOT NULL",
            (student_id,)
        ).fetchall()
    raw = [r[0] for r in scores]
    avg = round(sum(raw) / len(raw), 1) if raw else 0
    return {
        "done":       done,
        "in_progress": inprog,
        "needs_reeval": reeval,
        "avg_progress_score": avg,
    }


# ─── Assessments ───────────────────────────────────────────────────────────────

def save_assessment(student_id: int, subject: str, question: str,
                    student_answer: str, feedback: str, score: int) -> int:
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO assessments
               (student_id,subject,question,student_answer,feedback,score)
               VALUES (?,?,?,?,?,?)""",
            (student_id, subject, question, student_answer, feedback, score)
        )
        return cur.lastrowid


def get_assessments(student_id: int) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM assessments WHERE student_id=? ORDER BY created_at DESC",
            (student_id,)
        ).fetchall()
    return [dict(r) for r in rows]


# ─── Chat History ──────────────────────────────────────────────────────────────

def save_message(role: str, content: str, agent_used: str = "system"):
    with _conn() as c:
        c.execute(
            "INSERT INTO chat_history (role,content,agent_used) VALUES (?,?,?)",
            (role, content, agent_used)
        )


def get_chat_history(limit: int = 40) -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM chat_history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return list(reversed([dict(r) for r in rows]))


def clear_chat_history():
    with _conn() as c:
        c.execute("DELETE FROM chat_history")


# ─── Resources ─────────────────────────────────────────────────────────────────

def register_resource(filename: str, filepath: str,
                      file_type: str, chunk_count: int = 0):
    with _conn() as c:
        c.execute(
            """INSERT OR REPLACE INTO resources
               (filename,filepath,file_type,chunk_count,indexed) VALUES (?,?,?,?,1)""",
            (filename, filepath, file_type, chunk_count)
        )


def get_all_resources() -> list:
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM resources ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def delete_resource_record(filename: str):
    with _conn() as c:
        c.execute("DELETE FROM resources WHERE filename=?", (filename,))


# ─── Progress summary ──────────────────────────────────────────────────────────

def get_progress_summary(student_id: int) -> dict:
    with _conn() as c:
        lc = c.execute(
            "SELECT COUNT(*) FROM lessons WHERE student_id=?", (student_id,)
        ).fetchone()[0]
        ac = c.execute(
            "SELECT COUNT(*) FROM activities WHERE student_id=?", (student_id,)
        ).fetchone()[0]
        scores = c.execute(
            "SELECT score FROM assessments WHERE student_id=? AND score IS NOT NULL",
            (student_id,)
        ).fetchall()
        done = c.execute(
            "SELECT COUNT(*) FROM lesson_progress WHERE student_id=? AND status='done'",
            (student_id,)
        ).fetchone()[0]
        reeval = c.execute(
            "SELECT COUNT(*) FROM lesson_progress WHERE student_id=? AND status='needs-re-eval'",
            (student_id,)
        ).fetchone()[0]
    raw = [r[0] for r in scores]
    avg = round(sum(raw) / len(raw), 1) if raw else 0
    return {
        "lessons_completed":   lc,
        "activities_created":  ac,
        "assessments_taken":   len(raw),
        "average_score":       avg,
        "recent_scores":       raw[-10:],
        "progress_done":       done,
        "progress_reeval":     reeval,
    }


# ─── Calendar Events ───────────────────────────────────────────────────────────

def save_calendar_event(student_id: Optional[int], date: str, title: str,
                        description: str = "", event_type: str = "lesson") -> int:
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO calendar_events (student_id,date,title,description,event_type)
               VALUES (?,?,?,?,?)""",
            (student_id, date, title, description, event_type)
        )
        return cur.lastrowid


def get_calendar_events(student_id: Optional[int] = None) -> list:
    with _conn() as c:
        if student_id:
            rows = c.execute(
                "SELECT * FROM calendar_events WHERE student_id=? ORDER BY date",
                (student_id,)
            ).fetchall()
        else:
            rows = c.execute(
                "SELECT * FROM calendar_events ORDER BY date"
            ).fetchall()
    return [dict(r) for r in rows]


def update_calendar_event(event_id: int, title: str, description: str):
    with _conn() as c:
        c.execute(
            "UPDATE calendar_events SET title=?, description=? WHERE id=?",
            (title, description, event_id)
        )


def delete_calendar_event(event_id: int):
    with _conn() as c:
        c.execute("DELETE FROM calendar_events WHERE id=?", (event_id,))
