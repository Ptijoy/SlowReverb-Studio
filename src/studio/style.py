STYLE = """
* { font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 13px; color: #e8e9f0; }
QMainWindow, QWidget#root { background: #0f1016; }
QLabel#appTitle { font-size: 22px; font-weight: 700; }
QLabel#section { font-size: 14px; font-weight: 600; }
QLabel#dropTitle { font-size: 16px; font-weight: 600; }
QLabel#muted { color: #8b8fa3; }
QLabel#value { color: #a78bfa; font-weight: 600; min-width: 64px; }
QFrame#card { background: #171922; border: 1px solid #232634; border-radius: 14px; }
QFrame#dropZone { background: #141620; border: 2px dashed #343849; border-radius: 14px; }
QFrame#dropZone[active="true"] { background: #1c1a30; border-color: #8b5cf6; }
QPushButton { background: #232634; border: 1px solid #2f3345; border-radius: 9px; padding: 8px 16px; }
QPushButton:hover { background: #2d3142; border-color: #454a63; }
QPushButton:focus { border-color: #8b5cf6; }
QPushButton:checked { background: #6d44e0; border-color: #8b5cf6; font-weight: 600; }
QPushButton:disabled { color: #5a5e70; background: #1a1c26; border-color: #232634; }
QPushButton#primary { background: #7c4dff; border-color: #7c4dff; font-size: 15px; font-weight: 700; padding: 12px 28px; }
QPushButton#primary:hover { background: #8f66ff; }
QPushButton#primary:disabled { background: #2a2440; border-color: #2a2440; color: #6d6885; }
QPushButton#play { min-width: 92px; font-weight: 600; }
QLineEdit { background: #171922; border: 1px solid #2f3345; border-radius: 9px; padding: 8px 12px; selection-background-color: #6d44e0; }
QLineEdit:focus { border-color: #8b5cf6; }
QLineEdit:disabled { color: #5a5e70; }
QComboBox { background: #232634; border: 1px solid #2f3345; border-radius: 9px; padding: 9px 12px; min-width: 120px; }
QComboBox QAbstractItemView { background: #1c1e29; border: 1px solid #2f3345; selection-background-color: #6d44e0; }
QCheckBox { spacing: 10px; font-weight: 600; min-width: 110px; }
QCheckBox::indicator { width: 34px; height: 18px; border-radius: 9px; background: #2f3345; }
QCheckBox::indicator:checked { background: #8b5cf6; }
QSlider::groove:horizontal { height: 6px; border-radius: 3px; background: #2a2d3a; }
QSlider::sub-page:horizontal { border-radius: 3px; background: #8b5cf6; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -5px 0; border-radius: 8px; background: #f4f4f8; }
QSlider::sub-page:horizontal:disabled { background: #3a3d4d; }
QSlider::handle:horizontal:disabled { background: #5a5e70; }
QProgressBar { background: #232634; border: none; border-radius: 3px; max-height: 6px; }
QProgressBar::chunk { background: #22d3ee; border-radius: 3px; }
"""
