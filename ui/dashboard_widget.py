"""
HomeschoolAI — ui/dashboard_widget.py
Redesigned Parent Dashboard:
  Left  : Student running list
  Middle: AI Insights & Recommendations (linked to student progress)
  Top   : Calendar 📅 button → popup editable calendar
  Bottom: Embedded month-view calendar with scheduled events
"""
import os, sys
from datetime import date, datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QLabel, QPushButton, QTextEdit, QListWidget, QListWidgetItem,
    QFrame, QDialog, QDialogButtonBox, QLineEdit,
    QComboBox, QCalendarWidget, QScrollArea, QSizePolicy,
    QApplication, QFileDialog, QMessageBox,
)
from PyQt6.QtCore  import Qt, QThread, pyqtSignal, QDate, QTimer
from PyQt6.QtGui   import QFont, QTextCharFormat, QColor, QBrush

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db import (
    get_all_students, get_progress_summary, get_lessons,
    get_activities, get_progress_stats,
    save_calendar_event, get_calendar_events,
    update_calendar_event, delete_calendar_event,
)


# ── Background report worker ──────────────────────────────────────────────────
class ReportWorker(QThread):
    done  = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, students: list, parent=None):
        super().__init__(parent)
        self.students = students

    def run(self):
        try:
            from agents.dashboard_agent import DashboardAgent
            report = DashboardAgent().weekly_overview(self.students)
            self.done.emit(report)
        except Exception as e:
            self.error.emit(str(e))


# ── Student report worker (single student) ───────────────────────────────────
class StudentReportWorker(QThread):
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


# ── Calendar event editor dialog ─────────────────────────────────────────────
class CalendarEventDialog(QDialog):
    def __init__(self, selected_date: QDate, students: list,
                 event: dict = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📅 Schedule Event" if not event else "✏️ Edit Event")
        self.setMinimumWidth(420)
        self.setStyleSheet(
            "QDialog { background:#1e1e2e; color:#cdd6f4; }"
            "QLabel  { color:#cdd6f4; }"
            "QLineEdit, QTextEdit, QComboBox {"
            "  background:#252540; color:#cdd6f4; border:1px solid #45475a;"
            "  border-radius:6px; padding:4px 8px; }"
            "QDialogButtonBox QPushButton {"
            "  background:#313244; color:#cdd6f4; border:1px solid #45475a;"
            "  border-radius:6px; padding:6px 16px; min-width:80px; }"
            "QDialogButtonBox QPushButton:hover { background:#45475a; }"
        )

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(16, 16, 16, 16)

        layout.addWidget(QLabel(
            f"📅  {selected_date.toString('MMMM d, yyyy')}"
        ))

        # Title
        layout.addWidget(QLabel("Title:"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("e.g. Math Lesson, Science Activity…")
        if event: self.title_edit.setText(event.get("title",""))
        layout.addWidget(self.title_edit)

        # Type
        layout.addWidget(QLabel("Type:"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(["lesson", "activity", "quiz", "holiday", "other"])
        if event:
            idx = self.type_combo.findText(event.get("event_type","lesson"))
            if idx >= 0: self.type_combo.setCurrentIndex(idx)
        layout.addWidget(self.type_combo)

        # Student
        layout.addWidget(QLabel("Student (optional):"))
        self.student_combo = QComboBox()
        self.student_combo.addItem("— All students —", None)
        for s in students:
            self.student_combo.addItem(s["name"], s["id"])
        if event and event.get("student_id"):
            for i in range(self.student_combo.count()):
                if self.student_combo.itemData(i) == event["student_id"]:
                    self.student_combo.setCurrentIndex(i); break
        layout.addWidget(self.student_combo)

        # Description
        layout.addWidget(QLabel("Notes:"))
        self.desc_edit = QTextEdit()
        self.desc_edit.setPlaceholderText("Optional notes…")
        self.desc_edit.setMaximumHeight(80)
        if event: self.desc_edit.setPlainText(event.get("description",""))
        layout.addWidget(self.desc_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_data(self) -> dict:
        return {
            "title":       self.title_edit.text().strip(),
            "event_type":  self.type_combo.currentText(),
            "student_id":  self.student_combo.currentData(),
            "description": self.desc_edit.toPlainText().strip(),
        }


# ── Full-screen Calendar popup dialog ────────────────────────────────────────
class CalendarPopup(QDialog):
    events_changed = pyqtSignal()

    def __init__(self, students: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📅 Schedule Manager")
        self.resize(900, 620)
        self.students = students
        self._events: list = []
        self.setStyleSheet(
            "QDialog { background:#1e1e2e; color:#cdd6f4; }"
            "QLabel  { color:#cdd6f4; }"
            "QListWidget { background:#252540; border:1px solid #313244;"
            "  border-radius:8px; color:#cdd6f4; }"
            "QListWidget::item { padding:6px 10px; }"
            "QListWidget::item:selected { background:#89b4fa; color:#1e1e2e; }"
            "QPushButton { background:#313244; color:#cdd6f4; border:1px solid #45475a;"
            "  border-radius:6px; padding:5px 14px; }"
            "QPushButton:hover { background:#45475a; }"
        )
        self._setup_ui()
        self._load_events()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ── Left: calendar ────────────────────────────────────────────────────
        left = QWidget()
        ll   = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 6, 12)

        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.setMinimumWidth(380)
        self.calendar.setStyleSheet(
            "QCalendarWidget QAbstractItemView {"
            "  background:#252540; color:#cdd6f4; selection-background-color:#89b4fa;"
            "  selection-color:#1e1e2e; }"
            "QCalendarWidget QWidget#qt_calendar_navigationbar {"
            "  background:#181825; }"
            "QCalendarWidget QToolButton { color:#cdd6f4; background:#313244;"
            "  border-radius:4px; }"
            "QCalendarWidget QToolButton:hover { background:#45475a; }"
            "QCalendarWidget QSpinBox { color:#cdd6f4; background:#252540; }"
        )
        self.calendar.selectionChanged.connect(self._on_date_selected)
        ll.addWidget(self.calendar)

        cal_btns = QHBoxLayout()
        btn_add = QPushButton("➕  Add Event")
        btn_add.setStyleSheet(
            "QPushButton { background:#1e3a2a; color:#a6e3a1;"
            "border:1px solid #a6e3a1; border-radius:6px; padding:5px 14px; }"
            "QPushButton:hover { background:#a6e3a1; color:#1e1e2e; }"
        )
        btn_add.clicked.connect(self._add_event)
        cal_btns.addWidget(btn_add)
        cal_btns.addStretch()
        ll.addLayout(cal_btns)
        splitter.addWidget(left)

        # ── Right: event list for selected date ───────────────────────────────
        right = QWidget()
        rl    = QVBoxLayout(right)
        rl.setContentsMargins(6, 12, 12, 12)

        self.date_lbl = QLabel("Select a date to see events")
        self.date_lbl.setStyleSheet("font-size:14px; font-weight:700; color:#89b4fa;")
        rl.addWidget(self.date_lbl)

        self.event_list = QListWidget()
        rl.addWidget(self.event_list, stretch=1)

        ev_btns = QHBoxLayout()
        btn_edit = QPushButton("✏️  Edit")
        btn_edit.clicked.connect(self._edit_event)
        ev_btns.addWidget(btn_edit)
        btn_del = QPushButton("🗑  Delete")
        btn_del.setStyleSheet(
            "QPushButton { background:#3a1e1e; color:#f38ba8; border:1px solid #f38ba8;"
            "border-radius:6px; padding:5px 14px; }"
            "QPushButton:hover { background:#f38ba8; color:#1e1e2e; }"
        )
        btn_del.clicked.connect(self._delete_event)
        ev_btns.addWidget(btn_del)
        ev_btns.addStretch()
        rl.addLayout(ev_btns)
        splitter.addWidget(right)

        splitter.setSizes([420, 380])
        layout.addWidget(splitter, stretch=1)

        # Close button
        close_row = QHBoxLayout()
        close_row.setContentsMargins(12, 8, 12, 12)
        close_row.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        close_row.addWidget(btn_close)
        layout.addLayout(close_row)

    def _load_events(self):
        self._events = get_calendar_events()
        self._highlight_dates()
        self._on_date_selected()

    def _highlight_dates(self):
        """Bold-highlight days that have events on the calendar."""
        self.calendar.setDateTextFormat(QDate(), QTextCharFormat())  # clear all
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Weight.Bold)
        fmt.setForeground(QBrush(QColor("#89b4fa")))
        fmt.setBackground(QBrush(QColor("#1e2a3a")))
        dates_with_events = {ev["date"] for ev in self._events}
        for ds in dates_with_events:
            try:
                y, m, d_ = [int(x) for x in ds.split("-")]
                self.calendar.setDateTextFormat(QDate(y, m, d_), fmt)
            except Exception:
                pass

    def _on_date_selected(self):
        sel = self.calendar.selectedDate().toString("yyyy-MM-dd")
        self.date_lbl.setText(
            f"📅  {self.calendar.selectedDate().toString('MMMM d, yyyy')}"
        )
        self.event_list.clear()
        for ev in self._events:
            if ev["date"] == sel:
                icon = {"lesson":"📖","activity":"🎨","quiz":"📋",
                        "holiday":"🏖️"}.get(ev.get("event_type","other"), "📌")
                item = QListWidgetItem(f"  {icon}  {ev['title']}")
                if ev.get("description"):
                    item.setToolTip(ev["description"])
                item.setData(Qt.ItemDataRole.UserRole, ev)
                self.event_list.addItem(item)

    def _add_event(self):
        dlg = CalendarEventDialog(
            self.calendar.selectedDate(), self.students, parent=self
        )
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        data = dlg.get_data()
        if not data["title"]: return
        sel = self.calendar.selectedDate().toString("yyyy-MM-dd")
        save_calendar_event(
            data["student_id"], sel, data["title"],
            data["description"], data["event_type"]
        )
        self._load_events()
        self.events_changed.emit()

    def _edit_event(self):
        item = self.event_list.currentItem()
        if not item: return
        ev = item.data(Qt.ItemDataRole.UserRole)
        if not ev: return
        dlg = CalendarEventDialog(
            self.calendar.selectedDate(), self.students, event=ev, parent=self
        )
        if dlg.exec() != QDialog.DialogCode.Accepted: return
        data = dlg.get_data()
        if not data["title"]: return
        update_calendar_event(ev["id"], data["title"], data["description"])
        self._load_events()
        self.events_changed.emit()

    def _delete_event(self):
        item = self.event_list.currentItem()
        if not item: return
        ev = item.data(Qt.ItemDataRole.UserRole)
        if not ev: return
        confirm = QMessageBox.question(
            self, "Delete Event",
            f"Delete event '{ev['title']}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm != QMessageBox.StandardButton.Yes: return
        delete_calendar_event(ev["id"])
        self._load_events()
        self.events_changed.emit()


# ── Main Dashboard Widget ─────────────────────────────────────────────────────
class DashboardWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._report_worker: ReportWorker | None             = None
        self._student_report_worker: StudentReportWorker | None = None
        self._selected_student: dict | None                  = None
        self._setup_ui()
        QTimer.singleShot(200, self._load_data)

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Top toolbar ───────────────────────────────────────────────────────
        toolbar = QWidget()
        toolbar.setFixedHeight(52)
        toolbar.setStyleSheet("background:#181825; border-bottom:1px solid #313244;")
        tl = QHBoxLayout(toolbar)
        tl.setContentsMargins(16, 0, 16, 0)
        tl.setSpacing(10)

        title_lbl = QLabel("📊  Parent Dashboard")
        title_lbl.setStyleSheet(
            "font-size:17px; font-weight:800; color:#89b4fa; background:transparent;"
        )
        tl.addWidget(title_lbl)
        tl.addStretch()

        # Calendar button
        self.cal_btn = QPushButton("📅  Open Schedule")
        self.cal_btn.setMinimumHeight(34)
        self.cal_btn.setStyleSheet(
            "QPushButton { background:#252540; color:#89b4fa; border:1px solid #89b4fa;"
            "border-radius:8px; padding:4px 14px; font-size:13px; font-weight:600; }"
            "QPushButton:hover { background:#89b4fa; color:#1e1e2e; }"
        )
        self.cal_btn.clicked.connect(self._open_calendar)
        tl.addWidget(self.cal_btn)

        # AI Report button
        self.report_btn = QPushButton("🤖  AI Weekly Report")
        self.report_btn.setMinimumHeight(34)
        self.report_btn.setStyleSheet(
            "QPushButton { background:#1e3a2a; color:#a6e3a1; border:1px solid #a6e3a1;"
            "border-radius:8px; padding:4px 14px; font-size:13px; font-weight:600; }"
            "QPushButton:hover { background:#a6e3a1; color:#1e1e2e; }"
            "QPushButton:disabled { background:#252540; color:#45475a; border-color:#45475a; }"
        )
        self.report_btn.clicked.connect(self._generate_report)
        tl.addWidget(self.report_btn)

        # Save report button
        self.save_report_btn = QPushButton("💾  Save Report")
        self.save_report_btn.setEnabled(False)
        self.save_report_btn.setMinimumHeight(34)
        self.save_report_btn.setStyleSheet(
            "QPushButton { background:#313244; color:#cdd6f4; border:1px solid #45475a;"
            "border-radius:8px; padding:4px 14px; font-size:13px; }"
            "QPushButton:hover { background:#45475a; }"
            "QPushButton:disabled { color:#45475a; border-color:#45475a; }"
        )
        self.save_report_btn.clicked.connect(self._save_report)
        tl.addWidget(self.save_report_btn)

        root.addWidget(toolbar)

        # ── Body: left student list + right insight panel ─────────────────────
        body_splitter = QSplitter(Qt.Orientation.Horizontal)
        body_splitter.setHandleWidth(2)
        body_splitter.setStyleSheet("QSplitter::handle { background:#313244; }")

        # ── Left: student running list ────────────────────────────────────────
        left = QWidget()
        left.setMinimumWidth(200)
        left.setMaximumWidth(280)
        left.setStyleSheet("QWidget { background:#181825; }")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 8, 12)
        ll.setSpacing(8)

        stu_lbl = QLabel("👨‍👩‍👧  Students")
        stu_lbl.setStyleSheet("font-size:14px; font-weight:700; color:#89b4fa; background:transparent;")
        ll.addWidget(stu_lbl)

        self.student_list = QListWidget()
        self.student_list.setStyleSheet(
            "QListWidget { background:#1e1e2e; border:none; }"
            "QListWidget::item { padding:10px 8px; border-bottom:1px solid #252540; color:#cdd6f4; }"
            "QListWidget::item:selected { background:#2563eb; color:#ffffff; border-radius:6px; }"
            "QListWidget::item:hover { background:#252540; }"
        )
        self.student_list.currentItemChanged.connect(self._on_student_select)
        ll.addWidget(self.student_list, stretch=1)

        body_splitter.addWidget(left)

        # ── Middle: AI Insights ───────────────────────────────────────────────
        middle = QWidget()
        ml = QVBoxLayout(middle)
        ml.setContentsMargins(12, 12, 12, 12)
        ml.setSpacing(8)

        insight_lbl = QLabel("💡  AI Insights & Recommendations")
        insight_lbl.setStyleSheet(
            "font-size:14px; font-weight:700; color:#a6e3a1; background:transparent;"
        )
        ml.addWidget(insight_lbl)

        # Stats strip (shown when student selected)
        self.stats_strip = QWidget()
        self.stats_strip.setStyleSheet("background:transparent;")
        ssl = QHBoxLayout(self.stats_strip)
        ssl.setContentsMargins(0, 0, 0, 0)
        ssl.setSpacing(8)
        self._stat_cards = []
        for _ in range(4):
            c = self._make_stat_card("—", "—", "#313244", "#45475a")
            ssl.addWidget(c)
        ssl.addStretch()
        self.stats_strip.setVisible(False)
        ml.addWidget(self.stats_strip)

        self.insight_display = QTextEdit()
        self.insight_display.setReadOnly(True)
        self.insight_display.setFont(QFont("Helvetica Neue", 13))
        self.insight_display.setStyleSheet(
            "QTextEdit { background:#1a1a2e; border:none; padding:8px; }"
        )
        self.insight_display.setPlaceholderText(
            "Select a student to see their insights, or click 'AI Weekly Report' for all students."
        )
        ml.addWidget(self.insight_display, stretch=1)

        body_splitter.addWidget(middle)
        body_splitter.setSizes([220, 560])
        root.addWidget(body_splitter, stretch=1)

        # ── Bottom: mini calendar view ────────────────────────────────────────
        cal_section = QWidget()
        cal_section.setStyleSheet("background:#181825; border-top:1px solid #313244;")
        cal_section.setMaximumHeight(300)
        cl = QVBoxLayout(cal_section)
        cl.setContentsMargins(12, 8, 12, 8)
        cl.setSpacing(6)

        cal_hdr = QHBoxLayout()
        cal_ttl = QLabel("📆  This Month's Schedule")
        cal_ttl.setStyleSheet("font-size:13px; font-weight:700; color:#89b4fa; background:transparent;")
        cal_hdr.addWidget(cal_ttl)
        cal_hdr.addStretch()

        today_btn = QPushButton("Today")
        today_btn.setFixedHeight(26)
        today_btn.setStyleSheet(
            "QPushButton { background:#252540; color:#cdd6f4; border:1px solid #45475a;"
            "border-radius:5px; padding:0 10px; font-size:12px; }"
            "QPushButton:hover { background:#45475a; }"
        )
        today_btn.clicked.connect(self._go_today)
        cal_hdr.addWidget(today_btn)
        cl.addLayout(cal_hdr)

        self.mini_calendar = QCalendarWidget()
        self.mini_calendar.setGridVisible(True)
        self.mini_calendar.setNavigationBarVisible(True)
        self.mini_calendar.setMinimumHeight(220)
        self.mini_calendar.setStyleSheet(
            "QCalendarWidget QAbstractItemView {"
            "  background:#1e1e2e; color:#cdd6f4;"
            "  selection-background-color:#89b4fa; selection-color:#1e1e2e; }"
            "QCalendarWidget QWidget#qt_calendar_navigationbar { background:#181825; }"
            "QCalendarWidget QToolButton { color:#cdd6f4; background:#252540;"
            "  border-radius:4px; }"
            "QCalendarWidget QToolButton:hover { background:#45475a; }"
            "QCalendarWidget QSpinBox { color:#cdd6f4; background:#252540; border:none; }"
            "QCalendarWidget QAbstractItemView:enabled { font-size:12px; }"
        )
        # Double-click on mini calendar → open full schedule popup
        self.mini_calendar.activated.connect(self._open_calendar_on_date)
        cl.addWidget(self.mini_calendar)

        root.addWidget(cal_section)

        # store layout refs
        self._stats_layout = ssl

    # ── Stat card helper ──────────────────────────────────────────────────────
    def _make_stat_card(self, title: str, value: str,
                        bg: str, border: str) -> QFrame:
        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame {{ background:{bg}; border-radius:10px;"
            f"border:1px solid {border}; padding:6px 10px; }}"
        )
        frame.setMinimumWidth(100)
        frame.setMaximumWidth(150)
        vl = QVBoxLayout(frame)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(2)
        val_lbl = QLabel(value)
        val_lbl.setStyleSheet(
            f"font-size:18px; font-weight:800; color:{border};"
            "background:transparent; border:none;"
        )
        ttl_lbl = QLabel(title)
        ttl_lbl.setStyleSheet(
            "font-size:10px; color:#6c7086; background:transparent; border:none;"
        )
        vl.addWidget(val_lbl)
        vl.addWidget(ttl_lbl)
        frame._val_lbl  = val_lbl
        frame._ttl_lbl  = ttl_lbl
        frame._border   = border
        return frame

    def _update_stat_card(self, frame: QFrame, title: str, value: str,
                          bg: str = "#1e2a3a", border: str = "#89b4fa"):
        frame.setStyleSheet(
            f"QFrame {{ background:{bg}; border-radius:10px;"
            f"border:1px solid {border}; padding:6px 10px; }}"
        )
        frame._val_lbl.setText(value)
        frame._val_lbl.setStyleSheet(
            f"font-size:18px; font-weight:800; color:{border};"
            "background:transparent; border:none;"
        )
        frame._ttl_lbl.setText(title)

    # ─────────────────────────────────────────────────────────────────────────
    # DATA LOADING
    # ─────────────────────────────────────────────────────────────────────────
    def _load_data(self):
        students = get_all_students()
        self.student_list.clear()
        for s in students:
            stats = get_progress_summary(s["id"])
            item  = QListWidgetItem(
                f"  👤  {s['name']}\n"
                f"      {s['grade']}  ·  Avg {stats['average_score']}/100"
            )
            item.setData(Qt.ItemDataRole.UserRole, s)
            item.setSizeHint(item.sizeHint().__class__(0, 56))
            self.student_list.addItem(item)

        if not students:
            self.insight_display.setPlainText(
                "Welcome to HomeschoolAI!\n\n"
                "Get started:\n"
                "1. Go to the Students tab and add your child\n"
                "2. Upload learning materials in the Resources tab\n"
                "3. Come back to Chat and ask: 'Create a weekly plan for [name]'"
            )

        self._refresh_mini_calendar()

    def _on_student_select(self, current, _previous):
        if current is None:
            self._selected_student = None
            self.stats_strip.setVisible(False)
            return
        s = current.data(Qt.ItemDataRole.UserRole)
        if not s: return
        self._selected_student = s
        self._show_student_stats(s)
        self._generate_student_insight(s)

    def _show_student_stats(self, s: dict):
        sid   = s["id"]
        stats = get_progress_summary(sid)
        try:
            pstats = get_progress_stats(sid)
        except Exception:
            pstats = {}

        cards_data = [
            ("Lessons",     str(stats["lessons_completed"]),  "#89b4fa"),
            ("Materials",   str(stats["activities_created"]), "#cba6f7"),
            ("✅ Done",     str(pstats.get("done", 0)),       "#a6e3a1"),
            ("Avg Score",   f"{stats['average_score']}/100",  "#fab387"),
        ]

        # Re-use or rebuild stat cards
        while self._stats_layout.count() > 1:
            it = self._stats_layout.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        self._stat_cards = []

        for title, val, color in cards_data:
            c = self._make_stat_card(title, val, "#1e2a3a", color)
            self._stats_layout.insertWidget(len(self._stat_cards), c)
            self._stat_cards.append(c)

        self.stats_strip.setVisible(True)

    def _generate_student_insight(self, s: dict):
        if self._student_report_worker and self._student_report_worker.isRunning():
            return
        self.insight_display.setPlainText(
            f"Generating insights for {s['name']}… please wait."
        )
        self._student_report_worker = StudentReportWorker(s)
        self._student_report_worker.done.connect(self._on_insight_done)
        self._student_report_worker.error.connect(self._on_insight_error)
        self._student_report_worker.start()

    def _on_insight_done(self, report: str):
        self.insight_display.setPlainText(report)
        self.save_report_btn.setEnabled(True)
        self._student_report_worker = None

    def _on_insight_error(self, err: str):
        self.insight_display.setPlainText(
            f"⚠ Could not generate insight:\n{err}\n\n"
            "Make sure the model is loaded and try again."
        )
        self._student_report_worker = None

    # ── AI Weekly Report (all students) ──────────────────────────────────────
    def _generate_report(self):
        students = get_all_students()
        if not students:
            self.insight_display.setPlainText("No students enrolled yet."); return
        if self._report_worker and self._report_worker.isRunning(): return

        self.report_btn.setEnabled(False)
        self.report_btn.setText("⏳  Generating…")
        self.insight_display.setPlainText(
            "Generating AI weekly report for all students… please wait."
        )
        self.stats_strip.setVisible(False)

        self._report_worker = ReportWorker(students)
        self._report_worker.done.connect(self._on_report_done)
        self._report_worker.error.connect(self._on_report_error)
        self._report_worker.start()

    def _on_report_done(self, report: str):
        self.insight_display.setPlainText(report)
        self.report_btn.setEnabled(True)
        self.report_btn.setText("🤖  AI Weekly Report")
        self.save_report_btn.setEnabled(True)
        self._report_worker = None

    def _on_report_error(self, err: str):
        self.insight_display.setPlainText(
            f"⚠ Report generation failed:\n{err}\n\n"
            "Make sure the Phi-3 Mini model is loaded and try again."
        )
        self.report_btn.setEnabled(True)
        self.report_btn.setText("🤖  AI Weekly Report")
        self._report_worker = None

    def _save_report(self):
        text = self.insight_display.toPlainText()
        if not text.strip(): return
        today = datetime.now().strftime("%Y-%m-%d")
        path, fmt = QFileDialog.getSaveFileName(
            self, "Save AI Report",
            os.path.expanduser(f"~/Desktop/HomeschoolAI_Report_{today}.txt"),
            "Text File (*.txt);;Markdown (*.md);;All Files (*)"
        )
        if not path: return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"HomeschoolAI — Parent Dashboard Report\n")
                f.write(f"Generated: {datetime.now().strftime('%B %d, %Y  %I:%M %p')}\n")
                f.write("="*60 + "\n\n")
                f.write(text)
                f.write("\n\n— HomeschoolAI · Phi-3 Mini · 100% Local —\n")
            QMessageBox.information(self, "Saved", f"Report saved to:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Save Error", str(e))

    # ── Calendar actions ──────────────────────────────────────────────────────
    def _open_calendar(self):
        students = get_all_students()
        dlg = CalendarPopup(students, parent=self)
        dlg.events_changed.connect(self._refresh_mini_calendar)
        dlg.exec()
        self._refresh_mini_calendar()

    def _open_calendar_on_date(self, qdate: QDate):
        """Open full calendar popup with the clicked date pre-selected."""
        students = get_all_students()
        dlg = CalendarPopup(students, parent=self)
        dlg.calendar.setSelectedDate(qdate)
        dlg.events_changed.connect(self._refresh_mini_calendar)
        dlg.exec()
        self._refresh_mini_calendar()

    def _go_today(self):
        self.mini_calendar.setSelectedDate(QDate.currentDate())

    def _refresh_mini_calendar(self):
        """Highlight event days on the mini calendar."""
        self.mini_calendar.setDateTextFormat(QDate(), QTextCharFormat())  # clear
        events = get_calendar_events()
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Weight.Bold)
        fmt.setForeground(QBrush(QColor("#89b4fa")))
        fmt.setBackground(QBrush(QColor("#1e2a3a")))
        for ev in events:
            try:
                y, m, d_ = [int(x) for x in ev["date"].split("-")]
                self.mini_calendar.setDateTextFormat(QDate(y, m, d_), fmt)
            except Exception:
                pass

    # ── Public refresh ────────────────────────────────────────────────────────
    def refresh(self):
        self._load_data()
        if self._selected_student:
            sid = self._selected_student["id"]
            # Re-select same student in updated list
            for i in range(self.student_list.count()):
                item = self.student_list.item(i)
                s = item.data(Qt.ItemDataRole.UserRole)
                if s and s["id"] == sid:
                    self.student_list.setCurrentItem(item)
                    break
