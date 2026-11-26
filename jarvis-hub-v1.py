import sys
import subprocess
import threading
import webbrowser
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
)


DOSSIER = Path(__file__).resolve().parent


class JarvisHub(QWidget):
    def __init__(self):
        super().__init__()
        self.business_server = None
        self.business_thread = None

        self.setWindowTitle("J.A.R.V.I.S HUB - Centre de controle")
        self.resize(950, 500)

        self.setStyleSheet("""
            QWidget {
                background-color: #071722;
                color: white;
                font-family: Arial;
            }

            QLabel#titre {
                color: #39f5d2;
                font-size: 30px;
                font-weight: bold;
            }

            QLabel#sous_titre {
                color: #9eb8c4;
                font-size: 15px;
            }

            QPushButton {
                background-color: #102b3a;
                border: 2px solid #39f5d2;
                border-radius: 12px;
                color: white;
                font-size: 18px;
                font-weight: bold;
                padding: 25px;
            }

            QPushButton:hover {
                background-color: #17495d;
            }

            QLabel#statut {
                color: #39f5d2;
                font-size: 14px;
                padding: 10px;
            }
        """)

        layout = QVBoxLayout()
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(20)

        titre = QLabel("J.A.R.V.I.S HUB")
        titre.setObjectName("titre")
        titre.setAlignment(Qt.AlignCenter)

        sous_titre = QLabel("CENTRE DE CONTROLE DES MODULES")
        sous_titre.setObjectName("sous_titre")
        sous_titre.setAlignment(Qt.AlignCenter)

        layout.addWidget(titre)
        layout.addWidget(sous_titre)

        boutons_layout = QHBoxLayout()
        boutons_layout.setSpacing(20)

        self.bouton_business = QPushButton(
            "JARVIS BUSINESS\n\nGestion professionnelle"
        )

        self.bouton_content = QPushButton(
            "JARVIS CONTENT\n\nProjets video"
        )

        self.bouton_concours = QPushButton(
            "JARVIS CONCOURS\n\nRecherche de concours"
        )

        self.bouton_business.clicked.connect(self.ouvrir_business)
        self.bouton_content.clicked.connect(self.ouvrir_content)
        self.bouton_concours.clicked.connect(self.ouvrir_concours)

        boutons_layout.addWidget(self.bouton_business)
        boutons_layout.addWidget(self.bouton_content)
        boutons_layout.addWidget(self.bouton_concours)

        layout.addLayout(boutons_layout)

        self.statut = QLabel(
            "HUB operationnel - Selectionnez un module"
        )
        self.statut.setObjectName("statut")
        self.statut.setAlignment(Qt.AlignCenter)

        layout.addWidget(self.statut)

        self.setLayout(layout)

    def ouvrir_business(self):
        try:
            if self.business_server is None:
                from jarvis_v49_mobile import create_server

                # Port attribué par Windows : évite les conflits avec les anciennes sessions.
                self.business_server = create_server(port=0)
                self.business_thread = threading.Thread(
                    target=self.business_server.serve_forever,
                    name="JARVIS-Business-V49",
                    daemon=True,
                )
                self.business_thread.start()

            url = "http://127.0.0.1:" + str(self.business_server.server_port) + "/"
            webbrowser.open(url)
            self.statut.setText("BUSINESS V49 - Démonstration locale active")

            dialog = QMessageBox(self)
            dialog.setWindowTitle("JARVIS Business V49")
            dialog.setIcon(QMessageBox.Information)
            dialog.setText("Business V49 est démarré.")
            dialog.setInformativeText(
                "Adresse : " + url + "\\n\\n"
                "Clé de session :\\n" + self.business_server.jarvis_token
                + "\\n\\nCopie cette clé dans la page de déverrouillage."
            )
            dialog.setStandardButtons(QMessageBox.Ok)
            dialog.setTextInteractionFlags(
                Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard
            )
            dialog.exec()
        except Exception as exc:
            QMessageBox.critical(
                self,
                "JARVIS Business",
                "Impossible de démarrer Business V49 : " + str(exc),
            )

    def closeEvent(self, event):
        if self.business_server is not None:
            self.business_server.shutdown()
            self.business_server.server_close()
            self.business_server = None
        event.accept()

    def ouvrir_content(self):
        dossier_content = DOSSIER / "jarvis-content" / "projects"

        if dossier_content.exists():
            subprocess.Popen(
                ["explorer", str(dossier_content)]
            )
            self.statut.setText(
                "CONTENT - Dossier des projets ouvert"
            )
        else:
            QMessageBox.warning(
                self,
                "JARVIS Content",
                "Le dossier des projets video est introuvable."
            )

    def ouvrir_concours(self):
        fichier = DOSSIER / "jarvis-concours-v8-corrige.py"

        if fichier.exists():
            subprocess.Popen(
                [sys.executable, str(fichier)],
                cwd=str(DOSSIER)
            )
            self.statut.setText("CONCOURS - Module lance")
        else:
            QMessageBox.warning(
                self,
                "JARVIS Concours",
                "Le fichier du module Concours est introuvable."
            )


if __name__ == "__main__":
    application = QApplication(sys.argv)
    hub = JarvisHub()
    hub.show()
    sys.exit(application.exec())