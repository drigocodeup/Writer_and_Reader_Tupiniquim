from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class WelcomeWindow(QWidget):
    enter_requested = Signal()

    def __init__(self, project_root: Path) -> None:
        super().__init__()
        self.project_root = project_root
        self.setWindowTitle("Gerenciador RFID de Leitor USB")
        self.setMinimumSize(960, 620)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(42, 34, 42, 34)
        root.setSpacing(20)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo.setMinimumSize(420, 250)
        pixmap = QPixmap(str(self.project_root / "icons" / "tupiniquimlabel.png"))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(420, 250, Qt.KeepAspectRatio, Qt.SmoothTransformation))

        title = QLabel("Gerenciador RFID de Leitor USB")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 28pt; font-weight: 800; color: #064d7a;")

        subtitle = QLabel("Leitor USB de mesa M-ID10S")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("font-size: 15pt; color: #315c76;")

        card = QFrame()
        card.setObjectName("welcomeCard")
        card.setStyleSheet(
            "#welcomeCard { background: #eaf7ff; border: 1px solid #4ba3d4; border-radius: 6px; }"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(26, 22, 26, 22)
        card_layout.setSpacing(14)

        info = QLabel(
            "Sistema simples para leitura e exportacao de tags RFID.\n"
            "Use com leitor USB em modo teclado/HID ou USB serial."
        )
        info.setAlignment(Qt.AlignCenter)
        info.setStyleSheet("font-size: 12pt; color: #123e57;")

        partners = QHBoxLayout()
        partners.setSpacing(16)
        partners.addStretch()
        for name in ("BRAZIL.webp", "CESS.png", "CNPQ.png", "SGIMP.png", "UFF.png"):
            label = QLabel()
            label.setFixedSize(92, 54)
            label.setAlignment(Qt.AlignCenter)
            partner_pixmap = QPixmap(str(self.project_root / "icons" / name))
            if not partner_pixmap.isNull():
                label.setPixmap(partner_pixmap.scaled(label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            partners.addWidget(label)
        partners.addStretch()

        enter_button = QPushButton("Entrar no Sistema")
        enter_button.setMinimumHeight(38)
        enter_button.setFixedWidth(220)
        enter_button.clicked.connect(self.enter_requested.emit)

        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(enter_button)
        button_row.addStretch()

        card_layout.addWidget(info)
        card_layout.addLayout(partners)
        card_layout.addLayout(button_row)

        root.addStretch()
        root.addWidget(logo)
        root.addWidget(title)
        root.addWidget(subtitle)
        root.addWidget(card)
        root.addStretch()
