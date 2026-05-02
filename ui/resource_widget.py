"""
HomeschoolAI — ui/resource_widget.py  [NEW FILE]
Resource Manager tab — upload files, view index status, ask questions from docs.
"""
import os, sys
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QListWidget, QListWidgetItem, QLabel, QPushButton,
    QTextEdit, QLineEdit, QFileDialog, QProgressBar,
    QMessageBox, QGroupBox, QFrame,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui  import QFont

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agents.resource_agent import ResourceAgent
from database.db import get_all_resources

_resource_agent = ResourceAgent()


# ── Background indexing worker ────────────────────────────────────────────────
class IndexWorker(QThread):
    progress_msg = pyqtSignal(str)
    done         = pyqtSignal(dict)
    error        = pyqtSignal(str)

    def __init__(self, filepath: str):
        super().__init__()
        self.filepath = filepath

    def run(self):
        try:
            self.progress_msg.emit(f"Indexing {os.path.basename(self.filepath)}…")
            result = _resource_agent.index_file(self.filepath)
            self.done.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class AskWorker(QThread):
    done  = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, question: str):
        super().__init__()
        self.question = question

    def run(self):
        try:
            answer = _resource_agent.answer_from_resources(self.question)
            self.done.emit(answer)
        except Exception as e:
            self.error.emit(str(e))


# ── Resource Widget ───────────────────────────────────────────────────────────
class ResourceWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._index_worker = None
        self._ask_worker   = None
        self._setup_ui()
        self._load_resources()

    def _setup_ui(self):
        root = QHBoxLayout(self)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # ── Left: file list ───────────────────────────────────────────────────
        left = QWidget()
        left.setMinimumWidth(260)
        left.setMaximumWidth(320)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 8, 12)
        ll.setSpacing(8)

        title = QLabel("📂  Learning Materials")
        title.setObjectName("label_title")
        ll.addWidget(title)

        # Index stats
        self.stats_label = QLabel("No files indexed yet")
        self.stats_label.setObjectName("label_badge")
        ll.addWidget(self.stats_label)

        self.file_list = QListWidget()
        ll.addWidget(self.file_list, stretch=1)

        btn_upload = QPushButton("📤 Upload File")
        btn_upload.setObjectName("btn_success")
        btn_upload.clicked.connect(self._upload_file)
        ll.addWidget(btn_upload)

        btn_remove = QPushButton("🗑 Remove Selected")
        btn_remove.setObjectName("btn_danger")
        btn_remove.clicked.connect(self._remove_file)
        ll.addWidget(btn_remove)

        splitter.addWidget(left)

        # ── Right: Q&A panel ──────────────────────────────────────────────────
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(10)

        qa_group = QGroupBox("Ask Questions From Your Materials")
        qa_layout = QVBoxLayout(qa_group)

        instr = QLabel(
            "Ask any question and HomeschoolAI will search your uploaded\n"
            "files for the answer. Great for creating lessons from your books!"
        )
        instr.setStyleSheet("color:#a6adc8; font-size:12px;")
        qa_layout.addWidget(instr)

        self.question_input = QLineEdit()
        self.question_input.setPlaceholderText(
            "e.g. 'Summarize chapter 3' or 'What are the key math concepts?'"
        )
        self.question_input.setMinimumHeight(38)
        self.question_input.returnPressed.connect(self._ask)
        qa_layout.addWidget(self.question_input)

        ask_row = QHBoxLayout()
        self.ask_btn = QPushButton("🔍 Ask AI")
        self.ask_btn.setMinimumHeight(38)
        self.ask_btn.clicked.connect(self._ask)
        ask_row.addWidget(self.ask_btn)

        self.summarize_btn = QPushButton("📋 Summarize All")
        self.summarize_btn.setMinimumHeight(38)
        self.summarize_btn.clicked.connect(self._summarize)
        ask_row.addWidget(self.summarize_btn)
        qa_layout.addLayout(ask_row)

        rl.addWidget(qa_group)

        # Progress bar (shown during indexing)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setRange(0, 0)  # indeterminate
        rl.addWidget(self.progress_bar)

        self.status_label = QLabel("Upload a file to get started")
        self.status_label.setObjectName("label_warn")
        rl.addWidget(self.status_label)

        # Answer display
        answer_group = QGroupBox("Answer")
        answer_layout = QVBoxLayout(answer_group)
        self.answer_display = QTextEdit()
        self.answer_display.setReadOnly(True)
        self.answer_display.setFont(QFont("Helvetica Neue", 13))
        answer_layout.addWidget(self.answer_display)

        btn_export = QPushButton("📄 Export Answer as Text")
        btn_export.clicked.connect(self._export_answer)
        answer_layout.addWidget(btn_export)

        rl.addWidget(answer_group, stretch=1)

        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter)

    # ── File operations ───────────────────────────────────────────────────────
    def _upload_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Learning Material", "",
            "Learning files (*.pdf *.txt *.md *.docx);;All Files (*)"
        )
        if not path:
            return

        self._set_busy(True, f"Indexing {os.path.basename(path)}…")
        self._index_worker = IndexWorker(path)
        self._index_worker.progress_msg.connect(self._on_progress_msg)
        self._index_worker.done.connect(self._on_index_done)
        self._index_worker.error.connect(self._on_error)
        self._index_worker.start()

    def _on_index_done(self, result: dict):
        self._set_busy(False)
        if result["success"]:
            self.status_label.setText(
                f"✓ Indexed {result['chunks']} chunks successfully"
            )
            self._load_resources()
        else:
            self.status_label.setText(f"Error: {result['error']}")

    def _remove_file(self):
        item = self.file_list.currentItem()
        if not item:
            QMessageBox.information(self, "Remove", "Select a file first.")
            return
        filename = item.data(Qt.ItemDataRole.UserRole)
        confirm = QMessageBox.question(
            self, "Remove File",
            f"Remove '{filename}' from the index? The file will be deleted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            _resource_agent.remove_file(filename)
            self._load_resources()
            self.status_label.setText(f"Removed '{filename}'")

    # ── Q&A operations ────────────────────────────────────────────────────────
    def _ask(self):
        q = self.question_input.text().strip()
        if not q:
            return
        self._set_busy(True, "Searching materials and generating answer…")
        self._ask_worker = AskWorker(q)
        self._ask_worker.done.connect(self._on_answer)
        self._ask_worker.error.connect(self._on_error)
        self._ask_worker.start()

    def _summarize(self):
        self._set_busy(True, "Summarizing all uploaded materials…")
        self._ask_worker = AskWorker("Summarize the main topics and key concepts")
        self._ask_worker.done.connect(self._on_answer)
        self._ask_worker.error.connect(self._on_error)
        self._ask_worker.start()

    def _on_answer(self, answer: str):
        self._set_busy(False)
        self.answer_display.setPlainText(answer)
        self.status_label.setText("Answer generated ✓")

    def _export_answer(self):
        text = self.answer_display.toPlainText()
        if not text:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Answer", "answer.txt", "Text files (*.txt)"
        )
        if path:
            with open(path, "w") as f:
                f.write(text)
            self.status_label.setText(f"Saved to {path}")

    # ── UI helpers ────────────────────────────────────────────────────────────
    def _load_resources(self):
        self.file_list.clear()
        resources = get_all_resources()
        for r in resources:
            item = QListWidgetItem(
                f"  {r['filename']}\n  {r['chunk_count']} chunks · {r['file_type'].upper()}"
            )
            item.setData(Qt.ItemDataRole.UserRole, r["filename"])
            item.setSizeHint(item.sizeHint().__class__(0, 50))
            self.file_list.addItem(item)

        stats = _resource_agent.get_index_stats()
        self.stats_label.setText(
            f"  {stats['total_chunks']} chunks · {len(stats['sources'])} files  "
        )

    def _set_busy(self, busy: bool, msg: str = ""):
        self.ask_btn.setEnabled(not busy)
        self.summarize_btn.setEnabled(not busy)
        self.progress_bar.setVisible(busy)
        if msg:
            self.status_label.setText(msg)

    def _on_progress_msg(self, msg: str):
        self.status_label.setText(msg)

    def _on_error(self, err: str):
        self._set_busy(False)
        self.status_label.setText(f"Error: {err[:100]}")
