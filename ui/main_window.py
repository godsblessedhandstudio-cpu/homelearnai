"""
HomeschoolAI — ui/main_window.py  [NEW FILE]
Main application window — tabbed interface with Chat, Students,
Resources, and Dashboard tabs.
"""
import os, sys
from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QStatusBar, QPushButton,
    QSplitter,
)
from PyQt6.QtCore  import Qt, QThread, pyqtSignal
from PyQt6.QtGui   import QFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config        import APP_NAME, APP_VERSION, WINDOW_W, WINDOW_H
from ui.styles     import MAIN_STYLE
from ui.chat_widget      import ChatWidget
from ui.student_widget   import StudentWidget
from ui.resource_widget  import ResourceWidget
from ui.dashboard_widget import DashboardWidget
from agents.llm_engine   import preload, get_model_status
from database.db         import init_db, get_all_students, get_progress_summary
from rag.retriever       import load_index


# ── Model pre-loader thread ───────────────────────────────────────────────────
class ModelLoader(QThread):
    status_update = pyqtSignal(str)
    done          = pyqtSignal(bool)

    def run(self):
        self.status_update.emit("Loading Phi-3 Mini… (first run may take a moment)")
        from agents.llm_engine import _load_llm
        llm = _load_llm()
        self.done.emit(llm is not None)


# ── Main Window ───────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  v{APP_VERSION}")
        self.resize(WINDOW_W, WINDOW_H)
        self.setStyleSheet(MAIN_STYLE)
        self._setup_ui()
        self._start_model_load()

    def _setup_ui(self):
        # ── Central widget ────────────────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header bar ────────────────────────────────────────────────────────
        header = QWidget()
        header.setFixedHeight(56)
        header.setStyleSheet("background:#181825; border-bottom:1px solid #313244;")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 0, 20, 0)

        logo = QLabel(f"🎓  {APP_NAME}")
        logo.setStyleSheet(
            "font-size:20px; font-weight:800; color:#89b4fa; letter-spacing:1px;"
        )
        hl.addWidget(logo)
        hl.addStretch()

        self.model_badge = QLabel("⏳ Loading model…")
        self.model_badge.setStyleSheet(
            "background:#313244; border-radius:10px; padding:4px 12px; "
            "color:#fab387; font-size:12px; font-weight:600;"
        )
        hl.addWidget(self.model_badge)

        root.addWidget(header)

        # ── Main body: left tabs + permanent right chat ───────────────────────
        body_splitter = QSplitter(Qt.Orientation.Horizontal)
        body_splitter.setHandleWidth(2)
        body_splitter.setStyleSheet(
            "QSplitter::handle { background:#313244; }"
        )

        # Left: tab widget (Students, Resources, Dashboard)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        self.students_tab  = StudentWidget()
        self.resources_tab = ResourceWidget()
        self.dashboard_tab = DashboardWidget()

        self.tabs.addTab(self.students_tab,  "👨‍👩‍👧  Students")
        self.tabs.addTab(self.resources_tab, "📂  Resources")
        self.tabs.addTab(self.dashboard_tab, "📊  Dashboard")

        body_splitter.addWidget(self.tabs)

        # Right: ChatWidget — always visible, not inside any tab
        self.chat_tab = ChatWidget()

        # Thin separator line on the chat's left edge
        chat_wrapper = QWidget()
        chat_wrapper.setStyleSheet(
            "QWidget { border-left: 1px solid #313244; }"
        )
        cw_layout = QVBoxLayout(chat_wrapper)
        cw_layout.setContentsMargins(0, 0, 0, 0)
        cw_layout.setSpacing(0)

        chat_header = QLabel("💬  Chat")
        chat_header.setFixedHeight(36)
        chat_header.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        chat_header.setStyleSheet(
            "background:#181825; border-bottom:1px solid #313244; border-left:none;"
            "padding-left:16px; font-size:14px; font-weight:700; color:#89b4fa;"
        )
        cw_layout.addWidget(chat_header)
        cw_layout.addWidget(self.chat_tab, stretch=1)

        body_splitter.addWidget(chat_wrapper)

        # 55% left tabs, 45% chat
        body_splitter.setStretchFactor(0, 55)
        body_splitter.setStretchFactor(1, 45)
        body_splitter.setSizes([720, 580])

        # ── Signal wiring ─────────────────────────────────────────────────────
        # Refresh chat student list when students change
        self.students_tab.student_changed.connect(self.chat_tab.refresh_students)
        self.students_tab.student_changed.connect(self.dashboard_tab.refresh)

        # Refresh student lesson/material tabs when chat generates a lesson/activity
        self.chat_tab.lessons_updated.connect(self.students_tab.refresh)

        root.addWidget(body_splitter, stretch=1)

        # ── Status bar ────────────────────────────────────────────────────────
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage(
            f"{APP_NAME} {APP_VERSION}  ·  100% Local  ·  Powered by Phi-3 Mini + llama.cpp"
        )

    # ── Model loading ─────────────────────────────────────────────────────────
    def _start_model_load(self):
        """Load the LLM in background so the UI stays responsive."""
        self._loader = ModelLoader()
        self._loader.status_update.connect(self._on_model_status)
        self._loader.done.connect(self._on_model_ready)
        self._loader.start()

    def _on_model_status(self, msg: str):
        self.model_badge.setText(f"⏳ {msg}")
        self.status.showMessage(msg)
        self.chat_tab.update_model_status(f"⏳ {msg}")

    def _on_model_ready(self, success: bool):
        if success:
            self.model_badge.setText("✅ Phi-3 Mini Ready")
            self.model_badge.setStyleSheet(
                "background:#1e3a2a; border-radius:10px; padding:4px 12px; "
                "color:#a6e3a1; font-size:12px; font-weight:600;"
            )
            self.status.showMessage(
                "Phi-3 Mini loaded ✓  ·  100% Local  ·  Ready to teach!"
            )
            self.chat_tab.update_model_status("✅ Phi-3 Mini Ready")
        else:
            self.model_badge.setText("❌ Model Error")
            self.model_badge.setStyleSheet(
                "background:#3a1e1e; border-radius:10px; padding:4px 12px; "
                "color:#f38ba8; font-size:12px; font-weight:600;"
            )
            self.status.showMessage(
                "Model failed to load. Check setup.sh instructions."
            )
            self.chat_tab.update_model_status("❌ Model failed to load")
