APP_STYLESHEET = """
QMainWindow, QWidget {
    background: #cfe8f8;
    color: #09253b;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 10pt;
}

QGroupBox {
    border: 1px solid #4ba3d4;
    border-radius: 4px;
    margin-top: 12px;
    padding: 10px 8px 8px 8px;
    background: #d9eefb;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
    color: #064d7a;
    font-weight: 600;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: #f8fdff;
    border: 1px solid #3f98ca;
    border-radius: 2px;
    min-height: 23px;
    padding: 2px 5px;
}

QLineEdit:read-only {
    background: #edf6fb;
    color: #365a70;
}

QPushButton {
    border: 1px solid #2385bd;
    border-radius: 4px;
    padding: 5px 10px;
    color: #06293f;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #f4fbff, stop:0.45 #aee3fb, stop:1 #67c0ed);
}

QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #ffffff, stop:0.45 #c7efff, stop:1 #7cccf3);
}

QPushButton:pressed {
    background: #72bde5;
}

QPushButton:disabled {
    color: #7892a1;
    border-color: #94b9cc;
    background: #d6e5ed;
}

QTabWidget::pane {
    border: 1px solid #2f9bd0;
    background: #eaf7ff;
}

QTabBar::tab {
    background: #d6eefc;
    border: 1px solid #2f9bd0;
    border-bottom: none;
    padding: 7px 16px;
    min-width: 92px;
}

QTabBar::tab:selected {
    background: #ffffff;
    color: #064d7a;
    font-weight: 600;
}

QTableWidget {
    background: #ffffff;
    border: 1px solid #62aedd;
    gridline-color: #d7e7ef;
    selection-background-color: #9fddfb;
    alternate-background-color: #f2fbff;
}

QHeaderView::section {
    background: #d7ecfa;
    border: 1px solid #bad8e8;
    padding: 4px;
    color: #123e57;
    font-weight: 600;
}

QCheckBox, QRadioButton {
    background: transparent;
}

QSplitter::handle {
    background: #8bc8e8;
}
"""
