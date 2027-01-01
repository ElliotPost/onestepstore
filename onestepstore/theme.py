"""Colours and shapes for the window (Qt style sheet)."""

STYLE = """
* { font-family: "Segoe UI", "Inter", sans-serif; font-size: 14px; color: #1c2033; }
#page, QDialog, QMessageBox { background: #f5f6fa; }
#plain { background: #ffffff; }
QScrollArea { border: none; background: transparent; }

#header { background: #ffffff; border-bottom: 1px solid #e6e8f0; }
#brand { font-size: 20px; font-weight: 700; }
#panel, #card { background: #ffffff; border: 1px solid #e6e8f0; border-radius: 16px; }
#card:hover { border-color: #b9b5f5; }
#line { background: #f5f6fa; border-radius: 10px; }

#heading { font-size: 18px; font-weight: 700; }
#name { font-size: 15px; font-weight: 600; }
#price { font-size: 20px; font-weight: 700; color: #4f46e5; }
#total { font-size: 28px; font-weight: 700; }
#muted { color: #6b7185; }
#ok, #low, #out { font-size: 13px; font-weight: 600; }
#ok { color: #15803d; }
#low { color: #b45309; }
#out, #error { color: #dc2626; }

QPushButton {
    background: #ffffff; border: 1px solid #d8dbe6; border-radius: 10px;
    padding: 10px 18px; font-weight: 600;
}
QPushButton:hover { background: #f0f1f7; }
QPushButton:pressed { background: #e4e6f0; }
QPushButton:focus { border-color: #4f46e5; }
QPushButton:disabled { color: #b4b8c6; background: #f5f6fa; border-color: #e6e8f0; }

#primary { background: #4f46e5; border-color: #4f46e5; color: #ffffff; font-size: 16px; padding: 14px; }
#primary:hover { background: #4338ca; }
#primary:pressed { background: #3730a3; }
#primary:disabled { background: #c7c5f4; border-color: #c7c5f4; color: #ffffff; }
#quiet { border-color: transparent; color: #6b7185; }
#danger { color: #dc2626; }
#danger:hover { background: #fef2f2; border-color: #fecaca; }

#nav { border-color: transparent; border-radius: 18px; padding: 8px 22px; color: #6b7185; }
#nav:checked { background: #eeedfd; color: #4338ca; }

#step { font-size: 20px; padding: 0; min-width: 44px; max-width: 44px; min-height: 40px; }
#key { font-size: 20px; min-width: 60px; min-height: 36px; }

QLineEdit {
    background: #ffffff; border: 1px solid #d8dbe6; border-radius: 10px;
    padding: 9px 12px; selection-background-color: #4f46e5; selection-color: #ffffff;
}
QLineEdit:focus { border-color: #4f46e5; }
QLineEdit:disabled { color: #b4b8c6; background: #f5f6fa; }
#pin { font-size: 26px; }

QTableWidget { background: #ffffff; border: none; outline: none; }
QTableWidget::item { padding: 0 10px; border-bottom: 1px solid #eef0f6; }
QTableWidget::item:selected { background: #eeedfd; color: #1c2033; }
QHeaderView::section {
    background: #ffffff; border: none; border-bottom: 2px solid #e6e8f0;
    padding: 8px 10px; font-weight: 600; color: #6b7185;
}

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #cdd1de; border-radius: 3px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""
