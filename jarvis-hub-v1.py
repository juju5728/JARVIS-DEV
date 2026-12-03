import sys
import subprocess
import threading
import webbrowser
import json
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
    QComboBox,
    QGroupBox,
    QFormLayout,
)


DOSSIER = Path(__file__).resolve().parent


class JarvisHub(QWidget):
    def __init__(self):
        super().__init__()
        self.business_server = None
        self.business_thread = None
        self.voice_config_path = DOSSIER / "jarvis-content" / "voice-config.json"
        self.voice_script = DOSSIER / "jarvis-voice-tts.py"

        self.setWindowTitle("J.A.R.V.I.S HUB - Centre de controle")
        self.resize(1120, 500)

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
            "JARVIS CONCOURS V8\n\nInterface historique"
        )
        self.bouton_concours_v9 = QPushButton(
            "JARVIS CONCOURS V9\n\nRecherche RSS (pistes)"
        )

        self.bouton_business.clicked.connect(self.ouvrir_business)
        self.bouton_content.clicked.connect(self.ouvrir_content)
        self.bouton_concours.clicked.connect(self.ouvrir_concours)
        self.bouton_concours_v9.clicked.connect(self.lancer_recherche_concours_v9)

        boutons_layout.addWidget(self.bouton_business)
        boutons_layout.addWidget(self.bouton_content)
        boutons_layout.addWidget(self.bouton_concours)
        boutons_layout.addWidget(self.bouton_concours_v9)

        layout.addLayout(boutons_layout)

        # Réglages de narration partagés par les outils de production vidéo.
        voice_box = QGroupBox("VOIX DE NARRATION")
        voice_box.setStyleSheet(
            "QGroupBox { border: 1px solid #39f5d2; border-radius: 8px; "
            "margin-top: 10px; padding: 12px; color: #39f5d2; font-weight: bold; }"
            "QComboBox { background: #102b3a; color: white; padding: 8px; "
            "border: 1px solid #39f5d2; border-radius: 6px; }"
        )
        voice_form = QFormLayout(voice_box)
        self.voice_selector = QComboBox()
        self.voice_selector.addItem("Denise — Français naturel (féminin)", "fr-FR-DeniseNeural")
        self.voice_selector.addItem("Henri — Français naturel (masculin)", "fr-FR-HenriNeural")
        self.voice_selector.setCurrentIndex(0)
        self.voice_rate = QComboBox()
        self.voice_rate.addItem("Naturel — vitesse normale", "+0%")
        self.voice_rate.addItem("Légèrement plus lent", "-5%")
        self.voice_rate.addItem("Légèrement plus rapide", "+5%")
        voice_form.addRow("Voix :", self.voice_selector)
        voice_form.addRow("Débit :", self.voice_rate)

        voice_actions = QHBoxLayout()
        self.save_voice_button = QPushButton("ENREGISTRER LA VOIX")
        self.test_voice_button = QPushButton("ÉCOUTER UN ESSAI")
        self.install_voice_button = QPushButton("INSTALLER LE MOTEUR VOCAL")
        self.save_voice_button.setStyleSheet("padding: 10px; font-size: 13px;")
        self.test_voice_button.setStyleSheet("padding: 10px; font-size: 13px;")
        self.install_voice_button.setStyleSheet("padding: 10px; font-size: 13px;")
        self.save_voice_button.clicked.connect(self.enregistrer_voix)
        self.test_voice_button.clicked.connect(self.tester_voix)
        self.install_voice_button.clicked.connect(self.installer_moteur_vocal)
        voice_actions.addWidget(self.save_voice_button)
        voice_actions.addWidget(self.test_voice_button)
        voice_actions.addWidget(self.install_voice_button)
        voice_form.addRow(voice_actions)
        layout.addWidget(voice_box)
        self.charger_voix()

        self.statut = QLabel(
            "HUB operationnel - Selectionnez un module"
        )
        self.statut.setObjectName("statut")
        self.statut.setAlignment(Qt.AlignCenter)

        layout.addWidget(self.statut)

        self.setLayout(layout)

    def charger_voix(self):
        try:
            if self.voice_config_path.exists():
                config = json.loads(self.voice_config_path.read_text(encoding="utf-8"))
                voice = config.get("voice", "fr-FR-DeniseNeural")
                rate = config.get("rate", "+0%")
                voice_index = self.voice_selector.findData(voice)
                rate_index = self.voice_rate.findData(rate)
                if voice_index >= 0:
                    self.voice_selector.setCurrentIndex(voice_index)
                if rate_index >= 0:
                    self.voice_rate.setCurrentIndex(rate_index)
        except (OSError, json.JSONDecodeError):
            # Les valeurs par défaut restent sélectionnées si le fichier est absent ou invalide.
            pass

    def enregistrer_voix(self):
        config = {
            "provider": "edge-tts",
            "voice": self.voice_selector.currentData(),
            "rate": self.voice_rate.currentData(),
            "volume": "+0%",
            "pitch": "+0%",
        }
        try:
            self.voice_config_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.voice_config_path.with_suffix(".json.tmp")
            temporary.write_text(
                json.dumps(config, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(self.voice_config_path)
            self.statut.setText(
                "VOIX ENREGISTRÉE - " + self.voice_selector.currentText()
            )
        except OSError as exc:
            QMessageBox.critical(self, "Configuration vocale", str(exc))


    def installer_moteur_vocal(self):
        requirements = DOSSIER / "requirements-voice.txt"
        if not requirements.exists():
            QMessageBox.warning(
                self, "Installation vocale",
                "Le fichier requirements-voice.txt est absent du dossier JARVIS."
            )
            return
        try:
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            subprocess.Popen(
                [sys.executable, "-m", "pip", "install", "-r", str(requirements)],
                cwd=str(DOSSIER),
                creationflags=flags,
            )
            self.statut.setText(
                "INSTALLATION EDGE-TTS LANCÉE - Attendez la fin de la fenêtre console"
            )
        except OSError as exc:
            QMessageBox.critical(self, "Installation vocale", str(exc))

    def tester_voix(self):
        self.enregistrer_voix()
        if not self.voice_script.exists():
            QMessageBox.warning(
                self, "Test vocal",
                "Le moteur jarvis-voice-tts.py est absent du dossier JARVIS."
            )
            return
        try:
            subprocess.Popen(
                [sys.executable, str(self.voice_script), "--test"],
                cwd=str(DOSSIER),
            )
            self.statut.setText("GÉNÉRATION DE L'ESSAI VOCAL EN COURS")
        except OSError as exc:
            QMessageBox.critical(self, "Test vocal", str(exc))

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
                "Adresse : " + url + "\n\n"
                "Clé de session :\n" + self.business_server.jarvis_token
                + "\n\nCopie cette clé dans la page de déverrouillage."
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

    def lancer_recherche_concours_v9(self):
        """Lance explicitement la collecte RSS V9 ; les résultats restent non vérifiés."""
        fichier = DOSSIER / "jarvis_concours_v9.py"
        if not fichier.exists():
            QMessageBox.warning(
                self, "JARVIS Concours V9",
                "Le moteur V9 est introuvable dans le dossier JARVIS."
            )
            return
        try:
            flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
            subprocess.Popen(
                [sys.executable, str(fichier), "--rechercher"],
                cwd=str(DOSSIER),
                creationflags=flags,
            )
            self.statut.setText(
                "CONCOURS V9 - Recherche RSS lancée ; résultats à vérifier manuellement"
            )
        except OSError as exc:
            QMessageBox.critical(self, "JARVIS Concours V9", str(exc))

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