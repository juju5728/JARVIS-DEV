import sys
import math

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QFont


class JarvisInterface(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("JARVIS - Interface")
        self.resize(1100, 700)
        self.angle = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animer)
        self.timer.start(30)

    def animer(self):
        self.angle = (self.angle + 1) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.fillRect(self.rect(), QColor("#050D18"))

        centre_x = self.width() // 2
        centre_y = self.height() // 2

        painter.translate(centre_x, centre_y)

        # Anneaux lumineux
        for rayon in [120, 155, 190]:
            painter.setPen(
                QPen(QColor("#00CFFF"), 2)
            )
            painter.drawEllipse(
                -rayon, -rayon,
                rayon * 2, rayon * 2
            )

        # Anneau anime
        painter.save()
        painter.rotate(self.angle)

        painter.setPen(
            QPen(QColor("#00FFFF"), 6)
        )

        painter.drawArc(
            -175, -175, 350, 350,
            0, 110 * 16
        )

        painter.restore()

        # Noyau central
        painter.setBrush(QColor("#063D60"))
        painter.setPen(
            QPen(QColor("#00E5FF"), 3)
        )
        painter.drawEllipse(-95, -95, 190, 190)

        # Texte central
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(
            QFont("Arial", 25, QFont.Bold)
        )

        painter.drawText(
            -100, -30, 200, 60,
            Qt.AlignCenter,
            "J.A.R.V.I.S"
        )

        painter.setFont(QFont("Arial", 12))
        painter.setPen(QColor("#00E5FF"))

        painter.drawText(
            -120, 30, 240, 40,
            Qt.AlignCenter,
            "SYSTEM ONLINE"
        )

        painter.resetTransform()

        # En-tete
        painter.setFont(
            QFont("Arial", 17, QFont.Bold)
        )
        painter.setPen(QColor("#00CFFF"))

        painter.drawText(
            30, 45,
            "JARVIS - INTELLIGENCE ARTIFICIELLE"
        )

        painter.setFont(QFont("Arial", 11))
        painter.drawText(
            30, 80,
            "INTERFACE VISUELLE - VERSION 1"
        )


app = QApplication(sys.argv)

fenetre = JarvisInterface()
fenetre.show()

sys.exit(app.exec())