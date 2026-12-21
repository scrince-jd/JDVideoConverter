"""Dark theme (Qt style sheet)."""

DARK_THEME_QSS = """
/* Global Window & Typography */
QMainWindow, QWidget {
    background-color: #11131f;
    color: #e2e8f0;
    font-family: "Segoe UI", "Segoe UI Variable", -apple-system, sans-serif;
    font-size: 9pt;
    selection-background-color: #533483;
    selection-color: #ffffff;
}

QLabel, QCheckBox {
    background-color: transparent;
}
QFrame#header {
    background-color: #171b2d;
    border: 1px solid #262d48;
    border-radius: 6px;
}

/* Group Boxes / Cards */
QGroupBox {
    background-color: #171b2d;
    border: 1px solid #262d48;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 14px;
    padding-left: 10px;
    padding-right: 10px;
    padding-bottom: 10px;
    font-weight: bold;
    font-size: 8.5pt;
    color: #94a3b8;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    top: 2px;
    padding: 0 5px;
    background-color: #171b2d;
    color: #cbd5e1;
}

/* Buttons */
QPushButton {
    background-color: #222944;
    color: #f1f5f9;
    border: 1px solid #354068;
    border-radius: 5px;
    padding: 5px 12px;
    font-weight: 600;
    font-size: 8.5pt;
    min-height: 18px;
}
QPushButton:hover {
    background-color: #2f385c;
    border-color: #4b5a8e;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #1a2035;
    border-color: #e94560;
}
QPushButton:disabled {
    background-color: #151828;
    color: #475569;
    border-color: #1e2438;
}

/* Primary Accent Action Button */
QPushButton#primaryActionBtn {
    background-color: #e94560;
    color: #ffffff;
    border: 1px solid #ff5a77;
    font-weight: bold;
    padding: 7px 18px;
    font-size: 9.5pt;
}
QPushButton#primaryActionBtn:hover {
    background-color: #ff5270;
    border-color: #ff7891;
}
QPushButton#primaryActionBtn:pressed {
    background-color: #c72c47;
}
QPushButton#primaryActionBtn:disabled {
    background-color: #2a2233;
    color: #64748b;
    border-color: #3a2e46;
}

/* Cancel / Danger Button */
QPushButton#cancelBtn {
    background-color: #401920;
    color: #ff8e9e;
    border: 1px solid #6b2632;
    font-weight: bold;
    padding: 7px 14px;
    font-size: 9pt;
}
QPushButton#cancelBtn:hover {
    background-color: #5c1f2b;
    color: #ffffff;
    border-color: #e94560;
}
QPushButton#cancelBtn:disabled {
    background-color: #171a28;
    color: #475569;
    border-color: #1e2438;
}

/* Inputs, SpinBoxes & Combos */
QLineEdit, QSpinBox, QComboBox {
    background-color: #0b0e1a;
    color: #f8fafc;
    border: 1px solid #2a3350;
    border-radius: 4px;
    padding: 3px 6px;
    min-height: 20px;
    selection-background-color: #533483;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #e94560;
    background-color: #0f1322;
}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background-color: #131624;
    color: #4b5563;
    border-color: #1c2236;
}

QSpinBox {
    padding-right: 18px;
}
QSpinBox::up-button, QSpinBox::down-button {
    width: 16px;
    border-left: 1px solid #2a3350;
    background-color: #1c223a;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: #2d375c;
}

QComboBox {
    padding-right: 20px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #2a3350;
    background-color: #1c223a;
}
QComboBox QAbstractItemView {
    background-color: #171b2d;
    border: 1px solid #354068;
    color: #f1f5f9;
    selection-background-color: #533483;
    selection-color: #ffffff;
    padding: 3px;
}

/* Checkboxes */
QCheckBox {
    spacing: 6px;
    color: #e2e8f0;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border: 1px solid #3a456c;
    border-radius: 3px;
    background-color: #0b0e1a;
}
QCheckBox::indicator:hover {
    border-color: #e94560;
}
QCheckBox::indicator:checked {
    background-color: #e94560;
    border-color: #ff657f;
}
QCheckBox:disabled {
    color: #4b5563;
}
QCheckBox::indicator:disabled {
    background-color: #131624;
    border-color: #20263c;
}

/* Sliders */
QSlider::groove:horizontal {
    height: 5px;
    background: #0b0e1a;
    border: 1px solid #262d48;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #533483, stop:1 #e94560);
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #ffffff;
    border: 1px solid #e94560;
    width: 14px;
    margin-top: -5px;
    margin-bottom: -5px;
    border-radius: 7px;
}
QSlider::handle:horizontal:hover {
    background: #ffd6dc;
    border: 2px solid #ff4264;
}

/* Tables */
QTableWidget {
    background-color: #0b0e1a;
    alternate-background-color: #101424;
    border: 1px solid #232a44;
    border-radius: 5px;
    gridline-color: #181d30;
    color: #e2e8f0;
}
QTableWidget::item {
    padding: 3px 6px;
    border-bottom: 1px solid #151a2d;
}
QTableWidget::item:selected {
    background-color: #2b1f47;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #161a2c;
    color: #94a3b8;
    padding: 4px 6px;
    border: none;
    border-right: 1px solid #20263e;
    border-bottom: 1px solid #232a44;
    font-weight: 600;
    font-size: 8.5pt;
}

/* Progress Bar */
QProgressBar {
    background-color: #0b0e1a;
    border: 1px solid #262d48;
    border-radius: 5px;
    text-align: center;
    color: #ffffff;
    font-weight: bold;
    font-size: 8pt;
    min-height: 15px;
    max-height: 15px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #533483, stop:1 #e94560);
    border-radius: 4px;
}

/* Console Log */
QTextEdit#logConsole {
    background-color: #080a12;
    color: #cbd5e1;
    border: 1px solid #1d2238;
    border-radius: 5px;
    font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
    font-size: 8pt;
    line-height: 1.25;
}

/* Scrollbars */
QScrollBar:vertical {
    background: #0b0e1a;
    width: 8px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #272f4a;
    min-height: 20px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #39446a;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""
