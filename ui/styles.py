"""
HomeschoolAI — ui/styles.py  [NEW FILE]
PyQt6 stylesheet — warm, clean, child-friendly design.
"""

MAIN_STYLE = """
QMainWindow, QDialog {
    background-color: #1e1e2e;
    color: #cdd6f4;
}

QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: "Helvetica Neue", Arial;
    font-size: 14px;
}

/* ── Tabs ─────────────────────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #45475a;
    border-radius: 8px;
    background-color: #181825;
}
QTabBar::tab {
    background-color: #313244;
    color: #bac2de;
    padding: 10px 22px;
    margin-right: 2px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 600;
    font-size: 13px;
}
QTabBar::tab:selected {
    background-color: #89b4fa;
    color: #1e1e2e;
}
QTabBar::tab:hover:!selected {
    background-color: #45475a;
}

/* ── Buttons ─────────────────────────────────────────────────── */
QPushButton {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 8px;
    padding: 9px 18px;
    font-weight: 700;
    font-size: 13px;
    min-height: 36px;
}
QPushButton:hover {
    background-color: #b4befe;
}
QPushButton:pressed {
    background-color: #74c7ec;
}
QPushButton:disabled {
    background-color: #45475a;
    color: #6c7086;
}
QPushButton#btn_danger {
    background-color: #f38ba8;
}
QPushButton#btn_danger:hover {
    background-color: #eba0ac;
}
QPushButton#btn_success {
    background-color: #a6e3a1;
    color: #1e1e2e;
}
QPushButton#btn_warn {
    background-color: #fab387;
    color: #1e1e2e;
}

/* ── Text inputs ─────────────────────────────────────────────── */
QTextEdit, QPlainTextEdit {
    background-color: #181825;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 8px;
    padding: 8px;
    font-size: 14px;
    selection-background-color: #89b4fa;
    selection-color: #1e1e2e;
}
QLineEdit {
    background-color: #181825;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 7px 10px;
    font-size: 14px;
}
QLineEdit:focus, QTextEdit:focus {
    border: 1px solid #89b4fa;
}

/* ── ComboBox ────────────────────────────────────────────────── */
QComboBox {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 13px;
    min-height: 32px;
}
QComboBox::drop-down { border: none; }
QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #89b4fa;
    selection-background-color: #89b4fa;
    selection-color: #1e1e2e;
}

/* ── List / Tree ────────────────────────────────────────────── */
QListWidget, QTreeWidget {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 8px;
    padding: 4px;
    alternate-background-color: #1e1e2e;
}
QListWidget::item {
    padding: 8px 12px;
    border-radius: 6px;
    margin: 2px;
}
QListWidget::item:selected {
    background-color: #89b4fa;
    color: #1e1e2e;
}
QListWidget::item:hover:!selected {
    background-color: #313244;
}

/* ── Labels ──────────────────────────────────────────────────── */
QLabel {
    color: #cdd6f4;
}
QLabel#label_title {
    font-size: 22px;
    font-weight: 800;
    color: #89b4fa;
}
QLabel#label_section {
    font-size: 15px;
    font-weight: 700;
    color: #b4befe;
    padding-top: 8px;
}
QLabel#label_badge {
    background-color: #313244;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
    color: #a6e3a1;
}
QLabel#label_warn {
    color: #fab387;
    font-size: 12px;
}

/* ── Scroll bars ──────────────────────────────────────────────── */
QScrollBar:vertical {
    background: #181825;
    width: 8px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #45475a;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover { background: #89b4fa; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

/* ── Splitter ─────────────────────────────────────────────────── */
QSplitter::handle {
    background: #45475a;
    width: 2px;
}

/* ── Status bar ───────────────────────────────────────────────── */
QStatusBar {
    background-color: #181825;
    color: #6c7086;
    font-size: 12px;
    border-top: 1px solid #45475a;
}

/* ── Group boxes ──────────────────────────────────────────────── */
QGroupBox {
    border: 1px solid #45475a;
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px;
    font-weight: 600;
    color: #b4befe;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}
"""

# Chat bubble colours
BUBBLE_USER = "#313244"
BUBBLE_AI   = "#1e2a3a"
BUBBLE_SYS  = "#1e1e1e"
