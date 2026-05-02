"""
HomeschoolAI — ui/chat_widget.py  [MODIFIED]
iMessage-style chat:
  • User messages  → right, blue bubble
  • AI responses   → left, dark bubble with agent label
  • Thinking panel → live token stream + progress bar
  • Left sidebar   → student selector + quick-action buttons
  • After lesson   → "📚 Generate All Materials" button appears
"""
import os, sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit,
    QLineEdit, QPushButton, QLabel, QComboBox,
    QFrame, QProgressBar, QSplitter, QScrollArea,
    QSizePolicy,
)
from PyQt6.QtCore  import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui   import QFont, QTextCursor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.orchestrator       import route_stream, detect_intent
from agents.materials_generator import stream_generate_materials
from database.db import (
    save_message, get_chat_history, get_all_students,
    clear_chat_history, get_student,
)


# ─────────────────────────────────────────────────────────────────────────────
# Worker: streams the orchestrator route
# ─────────────────────────────────────────────────────────────────────────────
class StreamWorker(QThread):
    chunk_received  = pyqtSignal(str)
    meta_received   = pyqtSignal(str, str)              # agent, step
    response_done   = pyqtSignal(str, str, bool, dict)  # full, agent, saved, auto_mat
    error_occurred  = pyqtSignal(str)

    def __init__(self, message: str, student: dict | None):
        super().__init__()
        self.message = message
        self.student = student

    def run(self):
        try:
            full = ""; agent_name = "HomeschoolAI"; saved = False; auto_mat = {}
            for ev in route_stream(self.message, self.student):
                t = ev.get("type")
                if   t == "meta":  self.meta_received.emit(ev["agent"], ev["step"])
                elif t == "chunk": full += ev["text"]; self.chunk_received.emit(ev["text"])
                elif t == "done":
                    agent_name = ev["agent"]; saved = ev["saved"]
                    full = ev["full_response"]
                    auto_mat = ev.get("auto_materials", {})
            self.response_done.emit(full, agent_name, saved, auto_mat)
        except Exception as e:
            self.error_occurred.emit(str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Worker: generates all materials from a lesson plan
# ─────────────────────────────────────────────────────────────────────────────
class MaterialsWorker(QThread):
    step_update  = pyqtSignal(str, int, str)   # step_label, pct, material_type
    chunk_emit   = pyqtSignal(str, str)        # chunk, material_type
    all_done     = pyqtSignal(dict)            # results dict
    error        = pyqtSignal(str)

    def __init__(self, lesson_content: str, student: dict,
                 subject: str, topic: str, lesson_id: int = None):
        super().__init__()
        self.lesson_content = lesson_content
        self.student   = student
        self.subject   = subject
        self.topic     = topic
        self.lesson_id = lesson_id

    def run(self):
        try:
            for ev in stream_generate_materials(
                self.lesson_content, self.student,
                self.subject, self.topic,
                lesson_id=self.lesson_id,
            ):
                if ev["done"]:
                    self.all_done.emit(ev.get("results", {}))
                elif ev["chunk"]:
                    self.chunk_emit.emit(ev["chunk"], ev["material_type"])
                else:
                    self.step_update.emit(ev["step"], ev["pct"], ev["material_type"])
        except Exception as e:
            self.error.emit(str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Main Chat Widget
# ─────────────────────────────────────────────────────────────────────────────
class ChatWidget(QWidget):
    # Emitted when new lessons/materials are saved so student tab can refresh
    lessons_updated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker: StreamWorker | None    = None
        self._mat_worker: MaterialsWorker | None = None
        self._active_student: dict | None    = None
        self._streaming_buffer               = ""
        self._last_lesson_content            = ""
        self._last_lesson_subject            = ""
        self._last_lesson_topic              = ""
        self._last_lesson_id: int | None     = None
        self._last_agent                     = ""
        self._setup_ui()
        self._load_history()

    # ─────────────────────────────────────────────────────────────────────────
    # UI construction
    # ─────────────────────────────────────────────────────────────────────────
    def _setup_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ══════════════════════════════════════════════════════════════════════
        # LEFT SIDEBAR
        # ══════════════════════════════════════════════════════════════════════
        sidebar = QWidget()
        sidebar.setMinimumWidth(210)
        sidebar.setMaximumWidth(240)
        sidebar.setStyleSheet(
            "QWidget { background:#181825; border-right:1px solid #313244; }"
        )
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(12, 16, 12, 16)
        sl.setSpacing(8)

        # ── Logo ──────────────────────────────────────────────────────────────
        logo = QLabel("🎓 HomeschoolAI")
        logo.setStyleSheet(
            "font-size:16px; font-weight:800; color:#89b4fa;"
            "background:transparent; border:none; padding-bottom:2px;"
        )
        sl.addWidget(logo)

        # ── Quick Actions dropdown (right under logo) ──────────────────────
        _ACTIONS = [
            ("📅", "Weekly Plan",     "Create a weekly plan for"),
            ("📖", "Create Lesson",   "Create a lesson on"),
            ("🎯", "Create Activity", "Create an activity for"),
            ("✅", "Assess Answer",   "Assess this answer | Subject:  | Question:  | Answer: "),
            ("📊", "Show Progress",   "Show progress for"),
        ]
        self.quick_combo = QComboBox()
        self.quick_combo.setMinimumHeight(36)
        self.quick_combo.addItem("⚡  Quick Actions…")          # index 0 = placeholder
        for icon, label, template in _ACTIONS:
            self.quick_combo.addItem(f"{icon}  {label}", template)
        self.quick_combo.setStyleSheet(
            "QComboBox {"
            "  background:#313244; color:#cdd6f4; border-radius:8px;"
            "  padding:4px 10px; font-size:13px; font-weight:600; border:none;"
            "}"
            "QComboBox:disabled { color:#45475a; }"
            "QComboBox QAbstractItemView {"
            "  background:#313244; color:#cdd6f4;"
            "  border:1px solid #89b4fa;"
            "  selection-background-color:#89b4fa; selection-color:#1e1e2e;"
            "}"
        )
        self.quick_combo.currentIndexChanged.connect(self._on_quick_action)
        sl.addWidget(self.quick_combo)
        # keep a reference list for busy-state toggling
        self._quick_btns = [self.quick_combo]

        sl.addWidget(self._divider())

        # ── Student selector ──────────────────────────────────────────────────
        lbl_s = QLabel("STUDENT")
        lbl_s.setStyleSheet(
            "font-size:10px; font-weight:700; color:#6c7086;"
            "letter-spacing:1px; background:transparent; border:none;"
        )
        sl.addWidget(lbl_s)

        self.student_combo = QComboBox()
        self.student_combo.setMinimumHeight(34)
        self.student_combo.currentIndexChanged.connect(self._on_student_changed)
        self.student_combo.setStyleSheet(
            "QComboBox { background:#313244; border-radius:6px;"
            "padding:4px 8px; font-size:13px; border:none; color:#cdd6f4; }"
            "QComboBox QAbstractItemView { background:#313244; color:#cdd6f4; "
            "border:1px solid #89b4fa; selection-background-color:#89b4fa; "
            "selection-color:#1e1e2e; }"
        )
        sl.addWidget(self.student_combo)

        sl.addStretch()
        sl.addWidget(self._divider())

        btn_clear = QPushButton("🗑  Clear Chat")
        btn_clear.setMinimumHeight(34)
        btn_clear.setStyleSheet(
            "QPushButton { background:#3a1e1e; color:#f38ba8;"
            "border:1px solid #f38ba8; border-radius:6px; font-size:12px; }"
            "QPushButton:hover { background:#f38ba8; color:#1e1e2e; }"
        )
        btn_clear.clicked.connect(self._clear_chat)
        sl.addWidget(btn_clear)

        splitter.addWidget(sidebar)

        # ══════════════════════════════════════════════════════════════════════
        # RIGHT PANEL
        # ══════════════════════════════════════════════════════════════════════
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 12)
        rl.setSpacing(0)

        # ── Chat top-bar: model status badge (top-right) ──────────────────────
        topbar = QWidget()
        topbar.setFixedHeight(32)
        topbar.setStyleSheet(
            "QWidget { background:#12121e; border-bottom:1px solid #252540; }"
        )
        tb_layout = QHBoxLayout(topbar)
        tb_layout.setContentsMargins(12, 0, 12, 0)
        tb_layout.setSpacing(0)
        tb_layout.addStretch()

        self.model_status_lbl = QLabel("⏳ Loading Phi-3 Mini…")
        self.model_status_lbl.setStyleSheet(
            "background:#252540; border-radius:8px; padding:2px 10px;"
            "font-size:11px; font-weight:600; color:#fab387; border:none;"
        )
        tb_layout.addWidget(self.model_status_lbl)
        rl.addWidget(topbar)

        # ── Chat display ──────────────────────────────────────────────────────
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setFont(QFont("Helvetica Neue", 13))
        self.chat_display.setStyleSheet(
            "QTextEdit { background:#1a1a2e; border:none; padding:8px 4px; }"
        )
        rl.addWidget(self.chat_display, stretch=1)

        # ── "Generate All Materials" button (hidden until lesson generated) ──
        self.gen_mat_btn = QPushButton(
            "📚  Generate All Materials from Last Lesson Plan"
        )
        self.gen_mat_btn.setMinimumHeight(40)
        self.gen_mat_btn.setVisible(False)
        self.gen_mat_btn.setStyleSheet(
            "QPushButton {"
            "  background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "    stop:0 #4ade80, stop:1 #22d3ee);"
            "  color:#1e1e2e; font-weight:700; font-size:13px;"
            "  border:none; border-radius:0px; margin:0;"
            "}"
            "QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "  stop:0 #86efac, stop:1 #67e8f9); }"
            "QPushButton:disabled { background:#313244; color:#6c7086; }"
        )
        self.gen_mat_btn.clicked.connect(self._generate_all_materials)
        rl.addWidget(self.gen_mat_btn)

        # ── Thinking panel ────────────────────────────────────────────────────
        self.thinking_frame = QFrame()
        self.thinking_frame.setVisible(False)
        self.thinking_frame.setStyleSheet(
            "QFrame { background:#12121e; border:1px solid #313244; border-radius:10px; }"
        )
        tf = QVBoxLayout(self.thinking_frame)
        tf.setContentsMargins(12, 8, 12, 8)
        tf.setSpacing(4)

        hdr = QHBoxLayout()
        self.agent_lbl = QLabel("🧠  Agent is thinking…")
        self.agent_lbl.setStyleSheet(
            "font-size:12px; font-weight:700; color:#a6e3a1;"
            "background:transparent; border:none;"
        )
        hdr.addWidget(self.agent_lbl)
        hdr.addStretch()
        self.step_lbl = QLabel("")
        self.step_lbl.setStyleSheet(
            "font-size:11px; color:#6c7086; background:transparent; border:none;"
        )
        hdr.addWidget(self.step_lbl)
        tf.addLayout(hdr)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setFixedHeight(5)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(
            "QProgressBar { background:#313244; border-radius:2px; border:none; }"
            "QProgressBar::chunk { background:#89b4fa; border-radius:2px; }"
        )
        tf.addWidget(self.progress_bar)

        self.stream_display = QTextEdit()
        self.stream_display.setReadOnly(True)
        self.stream_display.setFont(QFont("Helvetica Neue", 12))
        self.stream_display.setFixedHeight(100)
        self.stream_display.setStyleSheet(
            "QTextEdit { background:#12121e; color:#a6adc8; border:none; padding:4px; }"
        )
        tf.addWidget(self.stream_display)

        self.token_lbl = QLabel("0 tokens")
        self.token_lbl.setStyleSheet(
            "font-size:10px; color:#45475a; background:transparent; border:none;"
        )
        tf.addWidget(self.token_lbl)

        rl.addWidget(self.thinking_frame)

        # ── Input row ─────────────────────────────────────────────────────────
        input_row = QHBoxLayout()
        input_row.setContentsMargins(12, 6, 12, 0)
        input_row.setSpacing(8)

        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText(
            "Type your request…  e.g. 'Create a Science lesson on cells for Emma'"
        )
        self.input_box.setMinimumHeight(42)
        self.input_box.returnPressed.connect(self._send)
        input_row.addWidget(self.input_box, stretch=1)

        self.send_btn = QPushButton("Send ➤")
        self.send_btn.setMinimumHeight(42)
        self.send_btn.setMinimumWidth(90)
        self.send_btn.clicked.connect(self._send)
        input_row.addWidget(self.send_btn)

        rl.addLayout(input_row)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter)

        self.refresh_students()

    # ── Helpers ───────────────────────────────────────────────────────────────
    @staticmethod
    def _divider():
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(
            "QFrame { background:#313244; max-height:1px; border:none; }"
        )
        return line

    # ── Students ──────────────────────────────────────────────────────────────
    def refresh_students(self):
        self.student_combo.blockSignals(True)
        self.student_combo.clear()
        self.student_combo.addItem("  All students", None)
        for s in get_all_students():
            self.student_combo.addItem(f"  {s['name']}  ({s['grade']})", s)
        self.student_combo.blockSignals(False)
        students = get_all_students()
        if students:
            self.student_combo.setCurrentIndex(1)
            self._active_student = students[0]

    def _on_student_changed(self, _idx):
        self._active_student = self.student_combo.currentData()
        name = (self._active_student["name"]
                if self._active_student else "All students")
        self.model_status_lbl.setText(f"👤 {name}")

    # ── Send / receive ────────────────────────────────────────────────────────
    def _send(self):
        text = self.input_box.text().strip()
        if not text or self._worker is not None:
            return
        self.input_box.clear()
        self._append_bubble("user", text, "You")
        save_message("user", text)
        self.gen_mat_btn.setVisible(False)
        self._start_stream(text)

    def _start_stream(self, message: str):
        self._streaming_buffer = ""
        self.stream_display.clear()
        self.token_lbl.setText("0 tokens")
        self.thinking_frame.setVisible(True)
        self.agent_lbl.setText("🧠  Routing to best agent…")
        self.step_lbl.setText("")
        self._set_busy(True)

        self._worker = StreamWorker(message, self._active_student)
        self._worker.meta_received.connect(self._on_meta)
        self._worker.chunk_received.connect(self._on_chunk)
        self._worker.response_done.connect(
            lambda full, agent, saved, am: self._on_done(full, agent, saved, am)
        )
        self._worker.error_occurred.connect(self._on_error)
        self._worker.start()

    def _on_meta(self, agent: str, step: str):
        self.agent_lbl.setText(f"🧠  {agent}  is working…")
        self.step_lbl.setText(step)
        self.model_status_lbl.setText(f"⚡ {agent}")

    def _on_chunk(self, chunk: str):
        self._streaming_buffer += chunk
        cursor = self.stream_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(chunk)
        self.stream_display.setTextCursor(cursor)
        self.stream_display.ensureCursorVisible()
        self.token_lbl.setText(f"~{len(self._streaming_buffer.split())} tokens")

    def _on_done(self, full: str, agent: str, saved: bool, auto_mat: dict = None):
        self._set_busy(False)
        QTimer.singleShot(900, lambda: self.thinking_frame.setVisible(False))

        self._append_bubble("assistant", full, f"🤖  {agent}")
        save_message("assistant", full, agent)
        note = "  · Saved ✓" if saved else ""
        self.model_status_lbl.setText(f"✅ {agent}{note}")
        self._last_agent = agent

        self._worker = None
        if saved:
            self.lessons_updated.emit()

        # Auto-generate materials if orchestrator flagged it
        if auto_mat and self._active_student:
            self._last_lesson_content = auto_mat.get("lesson_content", full)
            self._last_lesson_subject = auto_mat.get("subject",
                                         self._detect_subject_from_text(full))
            self._last_lesson_topic   = auto_mat.get("topic",
                                         self._detect_topic_from_text(full))
            self._last_lesson_id      = auto_mat.get("lesson_id")
            # Small delay so lesson bubble renders first, then auto-start
            QTimer.singleShot(1200, self._auto_generate_materials)
        else:
            # Fallback: show manual button if lesson was saved
            if agent in ("Lesson Planner", "Curriculum Architect") and self._active_student:
                self._last_lesson_content = full
                self._last_lesson_subject = self._detect_subject_from_text(full)
                self._last_lesson_topic   = self._detect_topic_from_text(full)
                self._last_lesson_id      = None
                self.gen_mat_btn.setVisible(True)
                self.gen_mat_btn.setEnabled(True)
                self.gen_mat_btn.setText(
                    f"📚  Generate All Materials  "
                    f"({self._last_lesson_subject} · {self._last_lesson_topic[:30]})"
                )

    def _on_error(self, err: str):
        self._set_busy(False)
        self.thinking_frame.setVisible(False)
        self._append_bubble("system", f"⚠ Error: {err}", "System")
        self.model_status_lbl.setText(f"❌ {err[:60]}")
        self._worker = None

    # ── Material generation ───────────────────────────────────────────────────
    def _generate_all_materials(self):
        if not self._last_lesson_content or not self._active_student:
            return
        self.gen_mat_btn.setEnabled(False)
        self.gen_mat_btn.setText("⏳  Generating materials…")

        # Show thinking panel in materials mode
        self._streaming_buffer = ""
        self.stream_display.clear()
        self.thinking_frame.setVisible(True)
        self.agent_lbl.setText("📚  Materials Generator is working…")
        self.step_lbl.setText("Creating Worksheet, Quiz & Activity…")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self._set_busy(True)

        self._mat_worker = MaterialsWorker(
            self._last_lesson_content,
            self._active_student,
            self._last_lesson_subject,
            self._last_lesson_topic,
            lesson_id=self._last_lesson_id,
        )
        self._mat_worker.step_update.connect(self._on_mat_step)
        self._mat_worker.chunk_emit.connect(self._on_mat_chunk)
        self._mat_worker.all_done.connect(self._on_mat_done)
        self._mat_worker.error.connect(self._on_mat_error)
        self._mat_worker.start()

    def _auto_generate_materials(self):
        """Auto-triggered after a lesson plan is saved — no user click required."""
        if not self._last_lesson_content or not self._active_student:
            return
        if self._mat_worker and self._mat_worker.isRunning():
            return
        self._append_bubble(
            "system",
            f"📚  Auto-generating Worksheet, Quiz & Activity for "
            f"'{self._last_lesson_topic[:40]}'…",
            "System"
        )
        self._generate_all_materials()

    def _on_mat_step(self, step: str, pct: int, mtype: str):
        self.agent_lbl.setText(f"📚  {step}")
        self.step_lbl.setText(mtype)
        self.progress_bar.setValue(pct)
        self.stream_display.clear()

    def _on_mat_chunk(self, chunk: str, mtype: str):
        cursor = self.stream_display.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(chunk)
        self.stream_display.setTextCursor(cursor)
        self.stream_display.ensureCursorVisible()

    def _on_mat_done(self, results: dict):
        self._set_busy(False)
        self.progress_bar.setRange(0, 0)  # back to indeterminate
        QTimer.singleShot(900, lambda: self.thinking_frame.setVisible(False))

        count = len(results)
        msg = (
            f"✅ **{count} materials auto-generated and saved to student profile!**\n\n"
            + "\n".join(
                f"• **{k}** — {len(v.split())} words"
                for k, v in results.items()
            )
            + "\n\n📂 Open the **Students → Materials** tab to view, edit and download them."
        )
        self._append_bubble("assistant", msg, "📚  Materials Generator")
        save_message("assistant", msg, "Materials Generator")
        self.model_status_lbl.setText(f"✅ {count} materials created")

        self.gen_mat_btn.setVisible(False)
        self._mat_worker = None
        self.lessons_updated.emit()

    def _on_mat_error(self, err: str):
        """Called when MaterialsWorker hits an exception."""
        self._set_busy(False)
        self.thinking_frame.setVisible(False)
        self.progress_bar.setRange(0, 0)
        # Re-enable the button so the user can retry
        self.gen_mat_btn.setEnabled(True)
        self.gen_mat_btn.setText("📚  Generate All Materials  (retry)")
        self.gen_mat_btn.setVisible(True)
        self._mat_worker = None
        self._append_bubble(
            "system",
            f"⚠  Material generation failed: {err}\n\nPlease try again.",
            "System"
        )
        self.model_status_lbl.setText(f"❌ {err[:70]}")

    # ── iMessage-style bubbles ────────────────────────────────────────────────
    def _append_bubble(self, role: str, text: str, label: str):
        escaped = (text
                   .replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;")
                   .replace("\n", "<br>")
                   .replace("**", ""))  # strip any markdown bold markers

        if role == "user":
            # ── Right-aligned blue bubble (iMessage user style) ───────────
            html = f"""
<table width="100%" cellpadding="0" cellspacing="4" border="0">
  <tr>
    <td width="22%"></td>
    <td align="right" valign="bottom" width="78%">
      <div style="background:#2563eb; color:#ffffff;
                  border-radius:18px 18px 4px 18px;
                  padding:10px 15px; font-size:13px; line-height:1.55;
                  display:inline-block; max-width:100%;">
        {escaped}
      </div>
      <br>
      <span style="font-size:10px; color:#6c7086;">You</span>
    </td>
  </tr>
</table>"""

        elif role == "assistant":
            # ── Left-aligned dark bubble (AI / agent style) ───────────────
            label_color = "#a6e3a1"
            html = f"""
<table width="100%" cellpadding="0" cellspacing="4" border="0">
  <tr>
    <td align="left" valign="bottom" width="78%">
      <span style="font-size:10px; color:{label_color};
                   font-weight:700; margin-left:4px;">{label}</span>
      <br>
      <div style="background:#252540; color:#e2e8f0;
                  border-radius:18px 18px 18px 4px;
                  padding:10px 15px; font-size:13px; line-height:1.55;
                  display:inline-block; max-width:100%;">
        {escaped}
      </div>
    </td>
    <td width="22%"></td>
  </tr>
</table>"""

        else:
            # ── Centered system message ───────────────────────────────────
            html = f"""
<div style="text-align:center; margin:8px 0;">
  <span style="background:#1e1e2e; color:#6c7086;
               border-radius:8px; padding:4px 12px;
               font-size:11px; font-style:italic;">
    {escaped}
  </span>
</div>"""

        self.chat_display.append(html)
        self.chat_display.verticalScrollBar().setValue(
            self.chat_display.verticalScrollBar().maximum()
        )

    # ── Quick actions ─────────────────────────────────────────────────────────
    def _on_quick_action(self, idx: int):
        """Called when user picks an item from the Quick Actions dropdown."""
        if idx <= 0:
            return
        template = self.quick_combo.itemData(idx)
        self.quick_combo.blockSignals(True)
        self.quick_combo.setCurrentIndex(0)   # reset to placeholder
        self.quick_combo.blockSignals(False)
        self._insert_template(template)

    def _insert_template(self, template: str):
        if self._worker is not None:
            return
        students = get_all_students()
        name = (self._active_student["name"]
                if self._active_student
                else (students[0]["name"] if students else "the student"))
        if template.rstrip().endswith("for"):
            self.input_box.setText(f"{template.rstrip()} {name}")
        else:
            self.input_box.setText(template)
        self.input_box.setFocus()

    # ── Busy state ────────────────────────────────────────────────────────────
    def _set_busy(self, busy: bool):
        self.send_btn.setEnabled(not busy)
        self.input_box.setEnabled(not busy)
        self.quick_combo.setEnabled(not busy)
        self.send_btn.setText("⏳" if busy else "Send ➤")

    # ── Clear ─────────────────────────────────────────────────────────────────
    def _clear_chat(self):
        clear_chat_history()
        self.chat_display.clear()
        self.gen_mat_btn.setVisible(False)
        self._append_bubble(
            "system",
            "Chat cleared. How can I help you today?",
            "System"
        )

    def _load_history(self):
        history = get_chat_history(20)
        if history:
            for msg in history:
                role  = msg.get("role", "system")
                label = "You" if role == "user" else f"🤖  {msg.get('agent_used','AI')}"
                self._append_bubble(role, msg["content"], label)
        else:
            self._append_bubble(
                "system",
                "👋 Welcome to HomeschoolAI!  Use the sidebar buttons or type below.",
                "System"
            )

    # ── Detect subject / topic from lesson text ───────────────────────────────
    @staticmethod
    def _detect_subject_from_text(text: str) -> str:
        text_lower = text.lower()
        for subj in ("math","science","history","english","reading",
                     "writing","art","music","coding"):
            if subj in text_lower:
                return subj.title()
        return "General"

    @staticmethod
    def _detect_topic_from_text(text: str) -> str:
        import re
        m = re.search(r"(?:lesson\s+(?:on|about|for)|topic[:\s]+)([^.\n]{5,50})",
                      text, re.IGNORECASE)
        return m.group(1).strip()[:40] if m else "Lesson Topic"

    # ── Called by MainWindow ──────────────────────────────────────────────────
    def update_model_status(self, status: str):
        self.model_status_lbl.setText(status)
        if "Ready" in status or "✅" in status:
            self.model_status_lbl.setStyleSheet(
                "background:#1a2e1a; border-radius:8px; padding:2px 10px;"
                "font-size:11px; font-weight:600; color:#a6e3a1; border:none;"
            )
        elif "Error" in status or "❌" in status:
            self.model_status_lbl.setStyleSheet(
                "background:#2e1a1a; border-radius:8px; padding:2px 10px;"
                "font-size:11px; font-weight:600; color:#f38ba8; border:none;"
            )
        else:
            self.model_status_lbl.setStyleSheet(
                "background:#252540; border-radius:8px; padding:2px 10px;"
                "font-size:11px; font-weight:600; color:#fab387; border:none;"
            )
