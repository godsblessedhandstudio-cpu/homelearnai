"""
HomeschoolAI — ui/student_widget.py
Student Manager — 4-tab layout per student:
  Tab 1  👤 Profile        — name / grade / age / notes + quick stats
  Tab 2  📅 Lesson Plans   — view/edit/delete lessons; Download/Save; Generate Materials
  Tab 3  📚 Materials      — auto-generated items grouped under their lesson plan (edit/delete)
  Tab 4  📈 Student Progress — per-lesson assessment tracker with status + score
"""
import os, sys, re
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QListWidget, QListWidgetItem, QLabel, QLineEdit,
    QPushButton, QComboBox, QTextEdit, QGroupBox,
    QFormLayout, QMessageBox, QTabWidget, QFrame,
    QProgressBar, QApplication, QSpinBox, QScrollArea,
    QFileDialog, QDialog, QDialogButtonBox,
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread
from PyQt6.QtGui  import QFont, QColor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db import (
    get_all_students, add_student, get_student,
    update_student, delete_student, get_progress_summary,
    get_lessons, get_assessments, get_activities,
    get_activities_for_lesson, get_lesson_progress,
    save_lesson_progress, get_progress_stats,
    PROGRESS_STATUSES,
    update_lesson, delete_lesson,
    update_activity, delete_activity,
)
from config import GRADE_LEVELS

_STATUS_ICONS = {
    "done":          "✅ Done",
    "in-progress":   "🔄 In Progress",
    "needs-re-eval": "⚠️ Needs Re-Eval",
}
_STATUS_COLORS = {
    "done":          "#a6e3a1",
    "in-progress":   "#89b4fa",
    "needs-re-eval": "#fab387",
}

_BTN_EDIT = (
    "QPushButton { background:#313244; color:#cdd6f4; border:1px solid #45475a;"
    "border-radius:6px; padding:4px 12px; font-size:12px; }"
    "QPushButton:hover { background:#45475a; }"
    "QPushButton:checked { background:#fab387; color:#1e1e2e; border-color:#fab387; font-weight:700; }"
)
_BTN_DELETE = (
    "QPushButton { background:#3a1e1e; color:#f38ba8; border:1px solid #f38ba8;"
    "border-radius:6px; padding:4px 12px; font-size:12px; }"
    "QPushButton:hover { background:#f38ba8; color:#1e1e2e; }"
)
_BTN_SAVE_EDIT = (
    "QPushButton { background:#1e3a2a; color:#a6e3a1; border:1px solid #a6e3a1;"
    "border-radius:6px; padding:4px 12px; font-size:12px; font-weight:700; }"
    "QPushButton:hover { background:#a6e3a1; color:#1e1e2e; }"
    "QPushButton:disabled { background:#252540; color:#45475a; border-color:#45475a; }"
)


# ── Materials generation thread ───────────────────────────────────────────────
class MatGenWorker(QThread):
    step_update = pyqtSignal(str, int)
    all_done    = pyqtSignal(dict)
    error       = pyqtSignal(str)

    def __init__(self, lesson_content, student, subject, topic,
                 lesson_id=None, parent=None):
        super().__init__(parent)
        self.lesson_content = lesson_content
        self.student        = student
        self.subject        = subject
        self.topic          = topic
        self.lesson_id      = lesson_id

    def run(self):
        try:
            from agents.materials_generator import stream_generate_materials
            for evt in stream_generate_materials(
                self.lesson_content, self.student,
                self.subject, self.topic,
                on_progress=lambda s, p: self.step_update.emit(s, p),
                lesson_id=self.lesson_id,
            ):
                if evt.get("done"):
                    self.all_done.emit(evt.get("results", {}))
        except Exception as exc:
            self.error.emit(str(exc))


# ── AI Report thread (non-blocking) ──────────────────────────────────────────
class ReportWorker(QThread):
    done  = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, student: dict, parent=None):
        super().__init__(parent)
        self.student = student

    def run(self):
        try:
            from agents.dashboard_agent import DashboardAgent
            report = DashboardAgent().get_student_summary(self.student)
            self.done.emit(report)
        except Exception as e:
            self.error.emit(str(e))


# ── Main widget ───────────────────────────────────────────────────────────────
class StudentWidget(QWidget):
    student_changed = pyqtSignal()
    lessons_updated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected_id: int | None         = None
        self._mat_worker:  MatGenWorker | None = None
        self._report_worker: ReportWorker | None = None
        self._lesson_edit_mode                = False
        self._mat_edit_mode                   = False
        self._current_lesson_id: int | None   = None
        self._current_activity_id: int | None = None
        self._setup_ui()
        self._load_students()

    # ─────────────────────────────────────────────────────────────────────────
    def _setup_ui(self):
        root = QHBoxLayout(self)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ── Left: student list ────────────────────────────────────────────────
        left = QWidget()
        left.setMinimumWidth(220)
        left.setMaximumWidth(280)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 8, 12)
        ll.setSpacing(8)

        lbl = QLabel("👨‍👩‍👧  Students")
        lbl.setObjectName("label_title")
        ll.addWidget(lbl)

        self.student_list = QListWidget()
        self.student_list.currentItemChanged.connect(self._on_select)
        ll.addWidget(self.student_list, stretch=1)

        btn_add = QPushButton("+ Add Student")
        btn_add.setObjectName("btn_success")
        btn_add.clicked.connect(self._new_student)
        ll.addWidget(btn_add)

        splitter.addWidget(left)

        # ── Right: 4-tab panel ────────────────────────────────────────────────
        self.right_tabs = QTabWidget()
        self.right_tabs.addTab(self._build_profile_tab(),   "👤  Profile")
        self.right_tabs.addTab(self._build_lessons_tab(),   "📅  Lesson Plans")
        self.right_tabs.addTab(self._build_materials_tab(), "📚  Materials")
        self.right_tabs.addTab(self._build_progress_tab(),  "📈  Student Progress")

        splitter.addWidget(self.right_tabs)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter)

    # ═════════════════════════════════════════════════════════════════════════
    # TAB 1 — PROFILE
    # ═════════════════════════════════════════════════════════════════════════
    def _build_profile_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        form_group = QGroupBox("Student Profile")
        form = QFormLayout(form_group)
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Full name")
        form.addRow("Name:", self.name_edit)

        self.grade_combo = QComboBox()
        self.grade_combo.addItems(GRADE_LEVELS)
        form.addRow("Grade:", self.grade_combo)

        self.age_edit = QLineEdit()
        self.age_edit.setPlaceholderText("e.g. 10")
        form.addRow("Age:", self.age_edit)

        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText(
            "Learning notes, interests, special needs, preferred style…")
        self.notes_edit.setMaximumHeight(90)
        form.addRow("Notes:", self.notes_edit)
        layout.addWidget(form_group)

        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("💾 Save Profile")
        self.save_btn.setObjectName("btn_success")
        self.save_btn.clicked.connect(self._save_student)
        btn_row.addWidget(self.save_btn)
        self.delete_btn = QPushButton("🗑 Delete Student")
        self.delete_btn.setObjectName("btn_danger")
        self.delete_btn.clicked.connect(self._delete_student)
        btn_row.addWidget(self.delete_btn)
        layout.addLayout(btn_row)

        stats_group = QGroupBox("Quick Stats")
        stats_layout = QVBoxLayout(stats_group)
        self.stats_display = QTextEdit()
        self.stats_display.setReadOnly(True)
        self.stats_display.setFont(QFont("Helvetica Neue", 12))
        self.stats_display.setMinimumHeight(160)
        stats_layout.addWidget(self.stats_display)

        rep_row = QHBoxLayout()
        self.btn_report = QPushButton("📊 Generate AI Report")
        self.btn_report.clicked.connect(self._generate_report)
        rep_row.addWidget(self.btn_report)
        self.btn_save_report = QPushButton("💾 Save Report…")
        self.btn_save_report.setEnabled(False)
        self.btn_save_report.clicked.connect(self._save_report)
        rep_row.addWidget(self.btn_save_report)
        stats_layout.addLayout(rep_row)
        layout.addWidget(stats_group, stretch=1)
        return tab

    # ═════════════════════════════════════════════════════════════════════════
    # TAB 2 — LESSON PLANS
    # ═════════════════════════════════════════════════════════════════════════
    def _build_lessons_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        header = QLabel("📅  Generated Lesson Plans")
        header.setObjectName("label_section")
        layout.addWidget(header)

        sp = QSplitter(Qt.Orientation.Vertical)

        top = QWidget()
        tl  = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(QLabel("Select a lesson to view:"))
        self.lesson_list = QListWidget()
        self.lesson_list.currentItemChanged.connect(self._on_lesson_select)
        tl.addWidget(self.lesson_list)
        sp.addWidget(top)

        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(6)

        self.lesson_view = QTextEdit()
        self.lesson_view.setReadOnly(True)
        self.lesson_view.setFont(QFont("Helvetica Neue", 12))
        self.lesson_view.setPlaceholderText("Select a lesson above to read it here…")
        bl.addWidget(self.lesson_view, stretch=1)

        # ── Action buttons row 1: download / save / delete ────────────────────
        action_row1 = QHBoxLayout()
        self.lesson_pdf_btn = QPushButton("📥 Download PDF")
        self.lesson_pdf_btn.setEnabled(False)
        self.lesson_pdf_btn.clicked.connect(self._export_lesson_pdf)
        action_row1.addWidget(self.lesson_pdf_btn)

        self.lesson_save_btn = QPushButton("💾 Save As…")
        self.lesson_save_btn.setEnabled(False)
        self.lesson_save_btn.clicked.connect(self._save_lesson_as)
        action_row1.addWidget(self.lesson_save_btn)

        self.lesson_edit_btn = QPushButton("✏️ Edit")
        self.lesson_edit_btn.setEnabled(False)
        self.lesson_edit_btn.setCheckable(True)
        self.lesson_edit_btn.setStyleSheet(_BTN_EDIT)
        self.lesson_edit_btn.clicked.connect(self._toggle_lesson_edit)
        action_row1.addWidget(self.lesson_edit_btn)

        self.lesson_save_edit_btn = QPushButton("💾 Save Edits")
        self.lesson_save_edit_btn.setEnabled(False)
        self.lesson_save_edit_btn.setStyleSheet(_BTN_SAVE_EDIT)
        self.lesson_save_edit_btn.clicked.connect(self._save_lesson_edits)
        action_row1.addWidget(self.lesson_save_edit_btn)

        self.lesson_delete_btn = QPushButton("🗑 Delete Lesson")
        self.lesson_delete_btn.setEnabled(False)
        self.lesson_delete_btn.setStyleSheet(_BTN_DELETE)
        self.lesson_delete_btn.clicked.connect(self._delete_lesson)
        action_row1.addWidget(self.lesson_delete_btn)
        bl.addLayout(action_row1)

        # ── Action buttons row 2: generate materials ──────────────────────────
        action_row2 = QHBoxLayout()
        self.gen_mat_btn = QPushButton("📚 Generate All Materials")
        self.gen_mat_btn.setObjectName("btn_success")
        self.gen_mat_btn.setEnabled(False)
        self.gen_mat_btn.clicked.connect(self._generate_materials)
        action_row2.addWidget(self.gen_mat_btn)
        action_row2.addStretch()
        bl.addLayout(action_row2)

        self.mat_progress = QProgressBar()
        self.mat_progress.setRange(0, 100)
        self.mat_progress.setVisible(False)
        self.mat_progress.setFixedHeight(18)
        bl.addWidget(self.mat_progress)
        self.mat_status_lbl = QLabel("")
        self.mat_status_lbl.setStyleSheet("color:#a6e3a1; font-size:11px;")
        self.mat_status_lbl.setVisible(False)
        bl.addWidget(self.mat_status_lbl)

        sp.addWidget(bottom)
        sp.setSizes([200, 400])
        layout.addWidget(sp, stretch=1)
        return tab

    # ═════════════════════════════════════════════════════════════════════════
    # TAB 3 — MATERIALS  (grouped under lesson plan title)
    # ═════════════════════════════════════════════════════════════════════════
    def _build_materials_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        header = QLabel("📚  Auto-Generated Materials")
        header.setObjectName("label_section")
        layout.addWidget(header)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Filter:"))
        self.mat_filter = QComboBox()
        self.mat_filter.addItems(["All", "Worksheet", "Quiz", "Activity"])
        self.mat_filter.currentTextChanged.connect(self._refresh_materials_list)
        filter_row.addWidget(self.mat_filter)
        filter_row.addStretch()
        layout.addLayout(filter_row)

        sp = QSplitter(Qt.Orientation.Vertical)

        top = QWidget()
        tl  = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        self.mat_list = QListWidget()
        self.mat_list.currentItemChanged.connect(self._on_material_select)
        tl.addWidget(self.mat_list)
        sp.addWidget(top)

        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(6)

        self.mat_view = QTextEdit()
        self.mat_view.setReadOnly(True)
        self.mat_view.setFont(QFont("Helvetica Neue", 12))
        self.mat_view.setPlaceholderText("Select a material above to view it here…")
        bl.addWidget(self.mat_view, stretch=1)

        mat_btn_row = QHBoxLayout()
        self.mat_pdf_btn = QPushButton("📥 Download PDF")
        self.mat_pdf_btn.setEnabled(False)
        self.mat_pdf_btn.clicked.connect(self._export_material_pdf)
        mat_btn_row.addWidget(self.mat_pdf_btn)

        self.mat_save_btn = QPushButton("💾 Save As…")
        self.mat_save_btn.setEnabled(False)
        self.mat_save_btn.clicked.connect(self._save_material_as)
        mat_btn_row.addWidget(self.mat_save_btn)

        self.mat_edit_btn = QPushButton("✏️ Edit")
        self.mat_edit_btn.setEnabled(False)
        self.mat_edit_btn.setCheckable(True)
        self.mat_edit_btn.setStyleSheet(_BTN_EDIT)
        self.mat_edit_btn.clicked.connect(self._toggle_mat_edit)
        mat_btn_row.addWidget(self.mat_edit_btn)

        self.mat_save_edit_btn = QPushButton("💾 Save Edits")
        self.mat_save_edit_btn.setEnabled(False)
        self.mat_save_edit_btn.setStyleSheet(_BTN_SAVE_EDIT)
        self.mat_save_edit_btn.clicked.connect(self._save_material_edits)
        mat_btn_row.addWidget(self.mat_save_edit_btn)

        self.mat_delete_btn = QPushButton("🗑 Delete")
        self.mat_delete_btn.setEnabled(False)
        self.mat_delete_btn.setStyleSheet(_BTN_DELETE)
        self.mat_delete_btn.clicked.connect(self._delete_material)
        mat_btn_row.addWidget(self.mat_delete_btn)

        mat_btn_row.addStretch()
        bl.addLayout(mat_btn_row)

        sp.addWidget(bottom)
        sp.setSizes([240, 360])
        layout.addWidget(sp, stretch=1)
        return tab

    # ═════════════════════════════════════════════════════════════════════════
    # TAB 4 — STUDENT PROGRESS
    # ═════════════════════════════════════════════════════════════════════════
    def _build_progress_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        header = QLabel("📈  Student Progress — Lesson Assessments")
        header.setObjectName("label_section")
        layout.addWidget(header)

        hint = QLabel(
            "For each lesson plan, track Worksheet / Quiz / Activity completion. "
            "Set status and score to update Quick Stats."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#6c7086; font-size:11px;")
        layout.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border:none; background:transparent; }")

        self._progress_container = QWidget()
        self._progress_layout    = QVBoxLayout(self._progress_container)
        self._progress_layout.setSpacing(12)
        self._progress_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self._progress_container)

        layout.addWidget(scroll, stretch=1)

        btn_save_all = QPushButton("💾  Save All Progress")
        btn_save_all.setObjectName("btn_success")
        btn_save_all.clicked.connect(self._save_all_progress)
        layout.addWidget(btn_save_all)

        return tab

    # ─── Progress card builder ────────────────────────────────────────────────
    def _build_progress_card(self, lesson: dict, progress_map: dict) -> QFrame:
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background:#1e2a3a; border-radius:10px;"
            "border:1px solid #313244; padding:6px; }"
        )
        cl = QVBoxLayout(card)
        cl.setSpacing(6)

        title_lbl = QLabel(f"📅  {lesson['subject']}  —  {lesson['title']}")
        title_lbl.setStyleSheet(
            "font-size:13px; font-weight:700; color:#89b4fa;"
            "background:transparent; border:none;"
        )
        cl.addWidget(title_lbl)

        if lesson.get("week_label"):
            wl = QLabel(lesson["week_label"])
            wl.setStyleSheet("color:#6c7086; font-size:11px; background:transparent; border:none;")
            cl.addWidget(wl)

        self._progress_widgets = getattr(self, "_progress_widgets", {})
        lid = lesson["id"]
        if lid not in self._progress_widgets:
            self._progress_widgets[lid] = {}

        for mtype in ("worksheet", "quiz", "activity", "lesson"):
            row_widget = QWidget()
            row_widget.setStyleSheet("background:transparent;")
            row = QHBoxLayout(row_widget)
            row.setContentsMargins(4, 0, 4, 0)
            row.setSpacing(8)

            icon = {"worksheet": "📝", "quiz": "📋",
                    "activity": "🎨", "lesson": "📖"}.get(mtype, "📄")
            lbl = QLabel(f"{icon}  {mtype.capitalize()}")
            lbl.setStyleSheet(
                "color:#cdd6f4; font-size:12px; min-width:90px;"
                "background:transparent; border:none;"
            )
            row.addWidget(lbl)

            status_combo = QComboBox()
            status_combo.setMinimumWidth(160)
            for key, display in _STATUS_ICONS.items():
                status_combo.addItem(display, key)

            existing   = progress_map.get(f"{lid}_{mtype}", {})
            cur_status = existing.get("status", "in-progress")
            idx = list(_STATUS_ICONS.keys()).index(cur_status) if cur_status in _STATUS_ICONS else 0
            status_combo.setCurrentIndex(idx)

            color = _STATUS_COLORS.get(cur_status, "#cdd6f4")
            status_combo.setStyleSheet(
                f"QComboBox {{ background:#252540; color:{color};"
                f"border-radius:6px; padding:2px 8px; font-size:12px; border:none; }}"
                f"QComboBox QAbstractItemView {{ background:#252540; color:#cdd6f4;"
                f"border:1px solid #89b4fa; }}"
            )
            status_combo.currentIndexChanged.connect(
                lambda _, c=status_combo: self._recolor_status(c)
            )
            row.addWidget(status_combo)

            score_spin = QSpinBox()
            score_spin.setRange(0, 100)
            score_spin.setSuffix(" / 100")
            score_spin.setValue(existing.get("score") or 0)
            score_spin.setFixedWidth(95)
            score_spin.setStyleSheet(
                "QSpinBox { background:#252540; color:#cdd6f4;"
                "border-radius:6px; padding:2px 4px; border:none; }"
            )
            row.addWidget(score_spin)
            row.addStretch()
            cl.addWidget(row_widget)

            self._progress_widgets[lid][mtype] = {
                "status_combo": status_combo,
                "score_spin":   score_spin,
                "lesson_id":    lid,
                "material_type": mtype,
            }

        return card

    def _recolor_status(self, combo: QComboBox):
        key   = combo.currentData()
        color = _STATUS_COLORS.get(key, "#cdd6f4")
        combo.setStyleSheet(
            f"QComboBox {{ background:#252540; color:{color};"
            f"border-radius:6px; padding:2px 8px; font-size:12px; border:none; }}"
            f"QComboBox QAbstractItemView {{ background:#252540; color:#cdd6f4;"
            f"border:1px solid #89b4fa; }}"
        )

    # ─────────────────────────────────────────────────────────────────────────
    # DATA LOADERS
    # ─────────────────────────────────────────────────────────────────────────
    def _load_students(self):
        self.student_list.clear()
        for s in get_all_students():
            item = QListWidgetItem(f"  {s['name']}\n  {s['grade']}")
            item.setData(Qt.ItemDataRole.UserRole, s["id"])
            item.setSizeHint(item.sizeHint().__class__(0, 52))
            self.student_list.addItem(item)

    def _on_select(self, current, _previous):
        if current is None:
            self._clear_form(); return
        sid = current.data(Qt.ItemDataRole.UserRole)
        self._selected_id = sid
        s = get_student(sid)
        if not s: return
        self.name_edit.setText(s["name"])
        idx = self.grade_combo.findText(s["grade"])
        if idx >= 0: self.grade_combo.setCurrentIndex(idx)
        self.age_edit.setText(str(s["age"] or ""))
        self.notes_edit.setPlainText(s.get("notes", ""))
        self._show_stats(sid)
        self._refresh_lessons_list()
        self._refresh_materials_list()
        self._refresh_progress_tab()

    # ─────────────────────────────────────────────────────────────────────────
    # PROFILE TAB LOGIC
    # ─────────────────────────────────────────────────────────────────────────
    def _show_stats(self, sid: int):
        stats = get_progress_summary(sid)
        try:
            pstats = get_progress_stats(sid)
        except Exception:
            pstats = {}

        lines = [
            f"📅 Lesson plans    : {stats['lessons_completed']}",
            f"📚 Materials made  : {stats['activities_created']}",
            f"✅ Progress done   : {pstats.get('done', stats.get('progress_done', 0))}",
            f"⚠️  Needs re-eval   : {pstats.get('needs_reeval', stats.get('progress_reeval', 0))}",
            f"⭐ Avg score       : {stats['average_score']}/100",
        ]
        recent = get_lessons(sid)[:3]
        if recent:
            lines += ["", "Recent lessons:"]
            for l in recent:
                lines.append(f"  • [{l['subject']}] {l['title']}")
        self.stats_display.setPlainText("\n".join(lines))

    def _new_student(self):
        self.student_list.clearSelection()
        self._selected_id = None
        self._clear_form()
        self.name_edit.setFocus()

    def _save_student(self):
        name  = self.name_edit.text().strip()
        grade = self.grade_combo.currentText()
        try:
            age = int(self.age_edit.text().strip()) if self.age_edit.text().strip() else 0
        except ValueError:
            age = 0
        notes = self.notes_edit.toPlainText().strip()
        if not name:
            QMessageBox.warning(self, "Validation", "Student name is required.")
            return
        if self._selected_id:
            update_student(self._selected_id, name, grade, age, {}, notes)
        else:
            add_student(name, grade, age, {}, notes)
        self._load_students()
        self.student_changed.emit()

    def _delete_student(self):
        if not self._selected_id: return
        s = get_student(self._selected_id)
        confirm = QMessageBox.question(
            self, "Delete Student",
            f"Delete {s['name']} and ALL their records? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            from database.db import delete_student as _del
            _del(self._selected_id)
            self._selected_id = None
            self._clear_form()
            self._load_students()
            self.student_changed.emit()

    def _clear_form(self):
        self.name_edit.clear()
        self.grade_combo.setCurrentIndex(0)
        self.age_edit.clear()
        self.notes_edit.clear()
        self.stats_display.clear()
        self.lesson_list.clear()
        self.lesson_view.clear()
        self.mat_list.clear()
        self.mat_view.clear()
        for btn in (self.lesson_pdf_btn, self.lesson_save_btn,
                    self.lesson_edit_btn, self.lesson_save_edit_btn,
                    self.lesson_delete_btn, self.gen_mat_btn,
                    self.mat_pdf_btn, self.mat_save_btn,
                    self.mat_edit_btn, self.mat_save_edit_btn, self.mat_delete_btn):
            btn.setEnabled(False)
        self._selected_id = None
        self._current_lesson_id   = None
        self._current_activity_id = None
        self._lesson_edit_mode = False
        self._mat_edit_mode    = False
        self.lesson_view.setReadOnly(True)
        self.mat_view.setReadOnly(True)
        self._clear_progress_cards()

    # ── AI Report (threaded) ─────────────────────────────────────────────────
    def _generate_report(self):
        if not self._selected_id:
            QMessageBox.information(self, "Report", "Select a student first."); return
        if self._report_worker and self._report_worker.isRunning():
            return
        s = get_student(self._selected_id)
        self.btn_report.setEnabled(False)
        self.btn_report.setText("⏳ Generating…")
        self.stats_display.setPlainText("Generating AI report… please wait.")
        self._report_worker = ReportWorker(s)
        self._report_worker.done.connect(self._on_report_done)
        self._report_worker.error.connect(self._on_report_error)
        self._report_worker.start()

    def _on_report_done(self, report: str):
        self.stats_display.setPlainText(report)
        self.btn_report.setEnabled(True)
        self.btn_report.setText("📊 Generate AI Report")
        self.btn_save_report.setEnabled(True)
        self._report_worker = None

    def _on_report_error(self, err: str):
        self.stats_display.setPlainText(f"Report generation failed:\n{err}")
        self.btn_report.setEnabled(True)
        self.btn_report.setText("📊 Generate AI Report")
        self._report_worker = None

    def _save_report(self):
        text = self.stats_display.toPlainText()
        if not text.strip():
            return
        s    = get_student(self._selected_id) if self._selected_id else {}
        name = re.sub(r"[^\w ]", "", s.get("name","Report"))[:30].strip().replace(" ","_")
        path, fmt = QFileDialog.getSaveFileName(
            self, "Save AI Report", os.path.expanduser(f"~/Desktop/Report_{name}.txt"),
            "Text File (*.txt);;All Files (*)"
        )
        if not path: return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"Student : {s.get('name','')}  ({s.get('grade','')})\n")
                f.write("="*60 + "\n\n")
                f.write(text)
                f.write("\n\n— HomeschoolAI · Phi-3 Mini · 100% Local —\n")
            QMessageBox.information(self, "Saved", f"Report saved to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    # ─────────────────────────────────────────────────────────────────────────
    # LESSON PLANS TAB LOGIC
    # ─────────────────────────────────────────────────────────────────────────
    def _refresh_lessons_list(self):
        self.lesson_list.clear()
        self.lesson_view.clear()
        for btn in (self.lesson_pdf_btn, self.lesson_save_btn,
                    self.lesson_edit_btn, self.lesson_save_edit_btn,
                    self.lesson_delete_btn, self.gen_mat_btn):
            btn.setEnabled(False)
        self._current_lesson_id = None
        if not self._selected_id: return

        lessons = get_lessons(self._selected_id)
        if not lessons:
            item = QListWidgetItem("  No lesson plans yet.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.lesson_list.addItem(item)
            return

        for lesson in lessons:
            label = f"  [{lesson['subject']}]  {lesson['title']}"
            if lesson.get("week_label"):
                label += f"  —  {lesson['week_label']}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, lesson)
            item.setSizeHint(item.sizeHint().__class__(0, 42))
            self.lesson_list.addItem(item)

    def _on_lesson_select(self, current, _previous):
        # Exit edit mode on selection change
        if self._lesson_edit_mode:
            self._set_lesson_edit_mode(False)
        if current is None:
            self.lesson_view.clear()
            for btn in (self.lesson_pdf_btn, self.lesson_save_btn,
                        self.lesson_edit_btn, self.lesson_save_edit_btn,
                        self.lesson_delete_btn, self.gen_mat_btn):
                btn.setEnabled(False)
            self._current_lesson_id = None
            return
        lesson = current.data(Qt.ItemDataRole.UserRole)
        if not lesson: return
        self.lesson_view.setPlainText(lesson.get("content", ""))
        self._current_lesson_id = lesson.get("id")
        for btn in (self.lesson_pdf_btn, self.lesson_save_btn,
                    self.lesson_edit_btn, self.lesson_delete_btn, self.gen_mat_btn):
            btn.setEnabled(True)
        self.lesson_save_edit_btn.setEnabled(False)

    # ── Edit mode toggle ──────────────────────────────────────────────────────
    def _toggle_lesson_edit(self, checked: bool):
        self._set_lesson_edit_mode(checked)

    def _set_lesson_edit_mode(self, on: bool):
        self._lesson_edit_mode = on
        self.lesson_view.setReadOnly(not on)
        self.lesson_edit_btn.setChecked(on)
        self.lesson_edit_btn.setText("✏️ Editing…" if on else "✏️ Edit")
        self.lesson_save_edit_btn.setEnabled(on)
        if on:
            self.lesson_view.setStyleSheet(
                "QTextEdit { background:#1e2a1e; border:1px solid #a6e3a1; }"
            )
        else:
            self.lesson_view.setStyleSheet("")

    def _save_lesson_edits(self):
        if not self._current_lesson_id: return
        new_content = self.lesson_view.toPlainText()
        item = self.lesson_list.currentItem()
        title = item.data(Qt.ItemDataRole.UserRole).get("title","Lesson") if item else "Lesson"
        try:
            update_lesson(self._current_lesson_id, title, new_content)
            # Refresh item data in list
            if item:
                d = dict(item.data(Qt.ItemDataRole.UserRole))
                d["content"] = new_content
                item.setData(Qt.ItemDataRole.UserRole, d)
            self._set_lesson_edit_mode(False)
            QMessageBox.information(self, "Saved", "Lesson plan updated ✓")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not save:\n{e}")

    # ── Delete lesson ─────────────────────────────────────────────────────────
    def _delete_lesson(self):
        if not self._current_lesson_id or not self._selected_id: return
        item = self.lesson_list.currentItem()
        lesson = item.data(Qt.ItemDataRole.UserRole) if item else {}

        linked = get_activities_for_lesson(self._current_lesson_id)
        n_mat  = len(linked)

        dlg = QMessageBox(self)
        dlg.setWindowTitle("Delete Lesson Plan")
        dlg.setText(
            f"<b>Permanently delete this lesson plan?</b><br><br>"
            f"📅 {lesson.get('subject','')} — {lesson.get('title','')}<br>"
            f"This will also delete <b>{n_mat} linked material(s)</b> and all progress records."
        )
        dlg.setInformativeText("Would you like to save all materials to a folder first?")
        save_first_btn = dlg.addButton("💾 Save All First…", QMessageBox.ButtonRole.ActionRole)
        delete_btn     = dlg.addButton("🗑 Delete Now",       QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn     = dlg.addButton("Cancel",              QMessageBox.ButtonRole.RejectRole)
        dlg.setDefaultButton(cancel_btn)
        dlg.exec()

        clicked = dlg.clickedButton()
        if clicked == cancel_btn:
            return

        if clicked == save_first_btn:
            self._save_lesson_and_materials_to_folder(lesson, linked)
            # Ask again to confirm deletion after save
            confirm = QMessageBox.question(
                self, "Confirm Delete",
                "All materials saved. Proceed with deletion?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return

        # Perform cascade delete
        delete_lesson(self._current_lesson_id)
        self._current_lesson_id = None
        self._refresh_lessons_list()
        self._refresh_materials_list()
        self._refresh_progress_tab()
        self._show_stats(self._selected_id)
        QMessageBox.information(self, "Deleted", "Lesson plan and all linked materials deleted.")

    def _save_lesson_and_materials_to_folder(self, lesson: dict, materials: list):
        """Batch-save lesson + all linked materials to a user-chosen folder."""
        folder = QFileDialog.getExistingDirectory(
            self, "Choose Folder to Save All", os.path.expanduser("~/Desktop"),
            QFileDialog.Option.ShowDirsOnly
        )
        if not folder: return
        s     = get_student(self._selected_id) if self._selected_id else {}
        subj  = re.sub(r"[^\w]","_", lesson.get("subject","General"))
        title = re.sub(r"[^\w ]","", lesson.get("title","Lesson"))[:40].strip().replace(" ","_")

        # Save lesson
        lpath = os.path.join(folder, f"LessonPlan_{subj}_{title}.txt")
        with open(lpath, "w", encoding="utf-8") as f:
            if s: f.write(f"Student : {s['name']}  ({s['grade']})\n")
            f.write(f"Subject : {lesson['subject']}\n")
            f.write(f"Title   : {lesson['title']}\n")
            f.write("-"*60+"\n\n")
            f.write(lesson.get("content",""))
            f.write("\n\n— HomeschoolAI · Phi-3 Mini · 100% Local —\n")

        # Save each material
        for act in materials:
            atype  = act.get("activity_type","material").capitalize()
            atitle = re.sub(r"[^\w ]","", act.get("title","material"))[:40].strip().replace(" ","_")
            mpath  = os.path.join(folder, f"{atype}_{atitle}.txt")
            with open(mpath, "w", encoding="utf-8") as f:
                if s: f.write(f"Student : {s['name']}  ({s['grade']})\n")
                f.write(f"Type    : {atype}\n")
                f.write(f"Title   : {act['title']}\n")
                f.write("-"*60+"\n\n")
                f.write(act.get("content",""))
                f.write("\n\n— HomeschoolAI · Phi-3 Mini · 100% Local —\n")

        QMessageBox.information(
            self, "Saved",
            f"Lesson plan + {len(materials)} materials saved to:\n{folder}"
        )

    # ── Export / Save lesson ──────────────────────────────────────────────────
    def _export_lesson_pdf(self):
        item = self.lesson_list.currentItem()
        if not item: return
        lesson = item.data(Qt.ItemDataRole.UserRole)
        if not lesson: return

        s    = get_student(self._selected_id) if self._selected_id else {}
        name = re.sub(r"[^\w ]","", lesson.get("title","Lesson"))[:40].strip().replace(" ","_")
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Lesson PDF",
            os.path.expanduser(f"~/Desktop/LessonPlan_{name}.pdf"),
            "PDF Files (*.pdf)"
        )
        if not path: return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            from ui.pdf_exporter import export_to_pdf_path
            export_to_pdf_path(lesson["title"], lesson["content"],
                               s.get("name",""), lesson["subject"],
                               "Lesson Plan", path)
            QApplication.restoreOverrideCursor()
            QMessageBox.information(self, "PDF Saved", f"Saved to:\n{path}")
        except ImportError:
            # Fallback to old export_to_pdf
            from ui.pdf_exporter import export_to_pdf
            auto = export_to_pdf(lesson["title"], lesson["content"],
                                 s.get("name",""), lesson["subject"], "Lesson_Plan")
            QApplication.restoreOverrideCursor()
            QMessageBox.information(self, "PDF Exported", f"Saved to:\n{auto}")
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Export Error", str(e))

    def _save_lesson_as(self):
        item = self.lesson_list.currentItem()
        if not item: return
        lesson = item.data(Qt.ItemDataRole.UserRole)
        if not lesson: return

        name  = re.sub(r"[^\w ]","", lesson.get("title","Lesson"))[:40].strip().replace(" ","_")
        path, fmt = QFileDialog.getSaveFileName(
            self, "Save Lesson Plan As",
            os.path.expanduser(f"~/Desktop/LessonPlan_{name}.txt"),
            "Text File (*.txt);;Markdown (*.md);;All Files (*)"
        )
        if not path: return
        try:
            s = get_student(self._selected_id) if self._selected_id else {}
            with open(path, "w", encoding="utf-8") as f:
                if s: f.write(f"Student : {s['name']}  ({s['grade']})\n")
                f.write(f"Subject : {lesson['subject']}\n")
                if lesson.get("week_label"): f.write(f"Week    : {lesson['week_label']}\n")
                f.write(f"Title   : {lesson['title']}\n")
                f.write("-"*60+"\n\n")
                f.write(lesson.get("content",""))
                f.write("\n\n— HomeschoolAI · Phi-3 Mini · 100% Local —\n")
            QMessageBox.information(self, "Saved", f"Lesson saved to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    # ── Generate materials ────────────────────────────────────────────────────
    def _generate_materials(self):
        if not self._selected_id: return
        item = self.lesson_list.currentItem()
        if not item: return
        lesson = item.data(Qt.ItemDataRole.UserRole)
        if not lesson: return
        if self._mat_worker and self._mat_worker.isRunning():
            QMessageBox.information(self, "Busy", "Generation is already running."); return
        student = get_student(self._selected_id)
        if not student: return
        self.mat_progress.setValue(0)
        self.mat_progress.setVisible(True)
        self.mat_status_lbl.setText("Starting…")
        self.mat_status_lbl.setVisible(True)
        self.gen_mat_btn.setEnabled(False)
        self.lesson_pdf_btn.setEnabled(False)
        self.lesson_save_btn.setEnabled(False)
        self._mat_worker = MatGenWorker(
            lesson.get("content",""), student,
            lesson.get("subject","General"), lesson.get("title","Lesson"),
            lesson_id=lesson.get("id"),
        )
        self._mat_worker.step_update.connect(self._on_mat_step)
        self._mat_worker.all_done.connect(self._on_mat_done)
        self._mat_worker.error.connect(self._on_mat_error)
        self._mat_worker.start()

    def _on_mat_step(self, label: str, pct: int):
        self.mat_progress.setValue(pct)
        self.mat_status_lbl.setText(label)

    def _on_mat_done(self, results: dict):
        self.mat_progress.setValue(100)
        self.mat_status_lbl.setText("✅ All materials generated!")
        self.gen_mat_btn.setEnabled(True)
        self.lesson_pdf_btn.setEnabled(True)
        self.lesson_save_btn.setEnabled(True)
        self._refresh_materials_list()
        self._refresh_progress_tab()
        self.right_tabs.setCurrentIndex(2)
        QMessageBox.information(self, "Materials Ready",
            f"Generated {len(results)} materials:\n"
            + "\n".join(f"  ✓  {k}" for k in results))

    def _on_mat_error(self, msg: str):
        self.mat_progress.setVisible(False)
        self.mat_status_lbl.setVisible(False)
        self.gen_mat_btn.setEnabled(True)
        self.lesson_pdf_btn.setEnabled(True)
        self.lesson_save_btn.setEnabled(True)
        QMessageBox.critical(self, "Generation Error", f"Failed:\n{msg}")

    # ─────────────────────────────────────────────────────────────────────────
    # MATERIALS TAB LOGIC  (grouped under lesson plan title)
    # ─────────────────────────────────────────────────────────────────────────
    def _refresh_materials_list(self):
        self.mat_list.clear()
        self.mat_view.clear()
        for btn in (self.mat_pdf_btn, self.mat_save_btn,
                    self.mat_edit_btn, self.mat_save_edit_btn, self.mat_delete_btn):
            btn.setEnabled(False)
        self._current_activity_id = None
        if not self._selected_id: return

        filter_text = self.mat_filter.currentText().lower()
        lessons     = get_lessons(self._selected_id)
        activities  = get_activities(self._selected_id)

        grouped: dict[int | None, list] = {}
        for act in activities:
            if filter_text != "all" and act.get("activity_type","").lower() != filter_text:
                continue
            lid = act.get("lesson_id")
            grouped.setdefault(lid, []).append(act)

        if not grouped:
            item = QListWidgetItem("  No materials yet.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.mat_list.addItem(item)
            return

        icons = {"worksheet": "📝", "quiz": "📋", "activity": "🎨"}

        for lesson in lessons:
            lid = lesson["id"]
            if lid not in grouped: continue

            hdr = QListWidgetItem(f"  📅  {lesson['subject']}  —  {lesson['title']}")
            hdr.setFlags(Qt.ItemFlag.NoItemFlags)
            hdr.setForeground(QColor("#89b4fa"))
            font = hdr.font(); font.setBold(True); hdr.setFont(font)
            self.mat_list.addItem(hdr)

            for act in grouped[lid]:
                atype = act.get("activity_type","activity").lower()
                icon  = icons.get(atype, "📄")
                item  = QListWidgetItem(f"      {icon}  {act['title']}")
                item.setData(Qt.ItemDataRole.UserRole, act)
                item.setSizeHint(item.sizeHint().__class__(0, 38))
                self.mat_list.addItem(item)

        if None in grouped:
            hdr = QListWidgetItem("  📂  Other Materials")
            hdr.setFlags(Qt.ItemFlag.NoItemFlags)
            hdr.setForeground(QColor("#6c7086"))
            self.mat_list.addItem(hdr)
            for act in grouped[None]:
                atype = act.get("activity_type","activity").lower()
                icon  = icons.get(atype, "📄")
                item  = QListWidgetItem(f"      {icon}  {act['title']}")
                item.setData(Qt.ItemDataRole.UserRole, act)
                item.setSizeHint(item.sizeHint().__class__(0, 38))
                self.mat_list.addItem(item)

    def _on_material_select(self, current, _previous):
        if self._mat_edit_mode:
            self._set_mat_edit_mode(False)
        if current is None:
            self.mat_view.clear()
            for btn in (self.mat_pdf_btn, self.mat_save_btn,
                        self.mat_edit_btn, self.mat_save_edit_btn, self.mat_delete_btn):
                btn.setEnabled(False)
            self._current_activity_id = None
            return
        act = current.data(Qt.ItemDataRole.UserRole)
        if not act: return
        self.mat_view.setPlainText(act.get("content",""))
        self._current_activity_id = act.get("id")
        for btn in (self.mat_pdf_btn, self.mat_save_btn,
                    self.mat_edit_btn, self.mat_delete_btn):
            btn.setEnabled(True)
        self.mat_save_edit_btn.setEnabled(False)

    # ── Edit mode toggle ──────────────────────────────────────────────────────
    def _toggle_mat_edit(self, checked: bool):
        self._set_mat_edit_mode(checked)

    def _set_mat_edit_mode(self, on: bool):
        self._mat_edit_mode = on
        self.mat_view.setReadOnly(not on)
        self.mat_edit_btn.setChecked(on)
        self.mat_edit_btn.setText("✏️ Editing…" if on else "✏️ Edit")
        self.mat_save_edit_btn.setEnabled(on)
        if on:
            self.mat_view.setStyleSheet(
                "QTextEdit { background:#1e2a1e; border:1px solid #a6e3a1; }"
            )
        else:
            self.mat_view.setStyleSheet("")

    def _save_material_edits(self):
        if not self._current_activity_id: return
        new_content = self.mat_view.toPlainText()
        item = self.mat_list.currentItem()
        act  = item.data(Qt.ItemDataRole.UserRole) if item else {}
        title = act.get("title","Material") if act else "Material"
        try:
            update_activity(self._current_activity_id, title, new_content)
            if item and act:
                d = dict(act)
                d["content"] = new_content
                item.setData(Qt.ItemDataRole.UserRole, d)
            self._set_mat_edit_mode(False)
            QMessageBox.information(self, "Saved", "Material updated ✓")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not save:\n{e}")

    # ── Delete material ───────────────────────────────────────────────────────
    def _delete_material(self):
        if not self._current_activity_id: return
        item = self.mat_list.currentItem()
        act  = item.data(Qt.ItemDataRole.UserRole) if item else {}
        confirm = QMessageBox.question(
            self, "Delete Material",
            f"Permanently delete this material?\n\n{act.get('title','')}\n\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm != QMessageBox.StandardButton.Yes: return
        delete_activity(self._current_activity_id)
        self._current_activity_id = None
        self._refresh_materials_list()

    # ── Export / Save material ────────────────────────────────────────────────
    def _export_material_pdf(self):
        item = self.mat_list.currentItem()
        if not item: return
        act = item.data(Qt.ItemDataRole.UserRole)
        if not act: return

        s     = get_student(self._selected_id) if self._selected_id else {}
        atype = act.get("activity_type","Material").capitalize()
        name  = re.sub(r"[^\w ]","", act.get("title","material"))[:40].strip().replace(" ","_")
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Material PDF",
            os.path.expanduser(f"~/Desktop/{atype}_{name}.pdf"),
            "PDF Files (*.pdf)"
        )
        if not path: return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            from ui.pdf_exporter import export_to_pdf_path
            export_to_pdf_path(act["title"], act["content"],
                               s.get("name",""), act.get("subject",""), atype, path)
            QApplication.restoreOverrideCursor()
            QMessageBox.information(self, "PDF Saved", f"Saved to:\n{path}")
        except ImportError:
            from ui.pdf_exporter import export_to_pdf
            auto = export_to_pdf(act["title"], act["content"],
                                 s.get("name",""), act.get("subject",""), atype)
            QApplication.restoreOverrideCursor()
            QMessageBox.information(self, "PDF Exported", f"Saved to:\n{auto}")
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Export Error", str(e))

    def _save_material_as(self):
        item = self.mat_list.currentItem()
        if not item: return
        act = item.data(Qt.ItemDataRole.UserRole)
        if not act: return

        atype = act.get("activity_type","material").capitalize()
        name  = re.sub(r"[^\w ]","", act.get("title","material"))[:40].strip().replace(" ","_")
        path, fmt = QFileDialog.getSaveFileName(
            self, "Save Material As",
            os.path.expanduser(f"~/Desktop/{atype}_{name}.txt"),
            "Text File (*.txt);;Markdown (*.md);;All Files (*)"
        )
        if not path: return
        try:
            s = get_student(self._selected_id) if self._selected_id else {}
            with open(path, "w", encoding="utf-8") as f:
                if s: f.write(f"Student : {s['name']}  ({s['grade']})\n")
                f.write(f"Subject : {act.get('subject','')}\n")
                f.write(f"Type    : {atype}\n")
                f.write(f"Title   : {act['title']}\n")
                f.write("-"*60+"\n\n")
                f.write(act.get("content",""))
                f.write("\n\n— HomeschoolAI · Phi-3 Mini · 100% Local —\n")
            QMessageBox.information(self, "Saved", f"Saved to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    # ─────────────────────────────────────────────────────────────────────────
    # STUDENT PROGRESS TAB LOGIC
    # ─────────────────────────────────────────────────────────────────────────
    def _refresh_progress_tab(self):
        self._clear_progress_cards()
        if not self._selected_id: return

        lessons = get_lessons(self._selected_id)
        if not lessons:
            lbl = QLabel("  No lesson plans yet. Generate a lesson in Chat first.")
            lbl.setStyleSheet("color:#6c7086; font-size:12px;")
            self._progress_layout.addWidget(lbl)
            return

        all_prog = get_lesson_progress(self._selected_id)
        prog_map = {f"{p['lesson_id']}_{p['material_type']}": p for p in all_prog}

        for lesson in lessons:
            card = self._build_progress_card(lesson, prog_map)
            self._progress_layout.addWidget(card)

    def _clear_progress_cards(self):
        while self._progress_layout.count():
            it = self._progress_layout.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        self._progress_widgets = {}

    def _save_all_progress(self):
        if not self._selected_id:
            QMessageBox.information(self, "Save Progress", "Select a student first.")
            return
        pw = getattr(self, "_progress_widgets", {})
        saved = 0
        for lid, mtypes in pw.items():
            for mtype, widgets in mtypes.items():
                status = widgets["status_combo"].currentData()
                score  = widgets["score_spin"].value() or None
                try:
                    save_lesson_progress(
                        self._selected_id, lid,
                        material_type=mtype,
                        status=status,
                        score=score,
                    )
                    saved += 1
                except Exception:
                    pass
        self._show_stats(self._selected_id)
        QMessageBox.information(self, "Saved", f"Progress saved for {saved} items ✓")

    # ─────────────────────────────────────────────────────────────────────────
    # PUBLIC REFRESH HOOKS
    # ─────────────────────────────────────────────────────────────────────────
    def refresh(self):
        if self._selected_id:
            self._refresh_lessons_list()
            self._refresh_materials_list()
            self._refresh_progress_tab()
            self._show_stats(self._selected_id)

    def refresh_for_student(self, student_id: int):
        self._selected_id = student_id
        self.refresh()
