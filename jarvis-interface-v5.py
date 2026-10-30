
import sys
import os

from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from PySide6.QtCore import Qt, QTimer, QProcess
from PySide6.QtGui import QPainter, QColor, QPen, QFont


class JarvisInterface(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("JARVIS - Interface V5 Gaming")
        self.resize(1200, 750)
        self.setMinimumSize(1100, 700)

        self.angle = 0
        self.etat = "DEMARRAGE"
        self.dernier_message = "Initialisation de JARVIS..."
        self.historique = ""
        self.processus = None

        # Boutons Gaming
        self.boutons_gaming = {}

        applications = [
            ("STEAM", "steam://open/main"),
            ("DISCORD", "discord://"),
            ("EPIC GAMES", "com.epicgames.launcher://"),
            (
                "FORTNITE",
                "com.epicgames.launcher://apps/Fortnite?action=launch&silent=true"
            ),
            ("BATTLE.NET", "battlenet://")
        ]

        for index, (nom, lien) in enumerate(applications):
            bouton = QPushButton(nom, self)
            bouton.setGeometry(
                950, 170 + index * 65, 190, 48
            )

            bouton.setStyleSheet("""
                QPushButton {
                    background-color: #071D30;
                    color: #00DFFF;
                    border: 1px solid #00CFFF;
                    border-radius: 8px;
                    font-size: 14px;
                    font-weight: bold;
                }

                QPushButton:hover {
                    background-color: #005577;
                    color: white;
                }

                QPushButton:pressed {
                    background-color: #0088AA;
                }
            """)

            bouton.clicked.connect(
                lambda checked=False, url=lien:
                self.ouvrir_application(url)
            )

            self.boutons_gaming[nom] = bouton

        # Animation du noyau
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animer)
        self.timer.start(30)

        # Démarrage du moteur vocal
        QTimer.singleShot(500, self.demarrer_jarvis)

    def ouvrir_application(self, lien):
        try:
            os.startfile(lien)
            self.dernier_message = "Ouverture de l'application..."
        except OSError as erreur:
            self.dernier_message = (
                "Impossible d'ouvrir l'application : "
                + str(erreur)
            )

        self.update()

    def demarrer_jarvis(self):
        dossier = os.path.dirname(os.path.abspath(__file__))

        python = os.path.join(
            dossier, ".venv", "Scripts", "python.exe"
        )

        moteur = os.path.join(
            dossier, "jarvis-vocal-auto-v7.py"
        )

        if not os.path.isfile(python):
            self.etat = "ERREUR"
            self.dernier_message = "Python introuvable"
            self.update()
            return

        if not os.path.isfile(moteur):
            self.etat = "ERREUR"
            self.dernier_message = "Moteur vocal V7 introuvable"
            self.update()
            return

        self.processus = QProcess(self)
        self.processus.setWorkingDirectory(dossier)

        self.processus.setProcessChannelMode(
            QProcess.MergedChannels
        )

        self.processus.readyReadStandardOutput.connect(
            self.lire_messages
        )

        self.processus.finished.connect(
            self.moteur_arrete
        )

        self.processus.start(
            python,
            ["-u", moteur]
        )

        self.etat = "CHARGEMENT"
        self.dernier_message = "Chargement du moteur vocal..."
        self.update()

    def lire_messages(self):
        donnees = bytes(
            self.processus.readAllStandardOutput()
        ).decode("utf-8", errors="replace")

        self.historique += donnees

        lignes = self.historique.split("\n")
        self.historique = lignes.pop()

        for ligne in lignes:
            self.analyser_message(ligne.strip())

    def analyser_message(self, ligne):
        if not ligne:
            return

        print(ligne)

        texte = ligne.lower()

        if (
            "activation detectee" in texte
            or "activation détectée" in texte
        ):
            self.etat = "ACTIVATION"
            self.dernier_message = "Bonjour Monsieur"

        elif "en attente de votre question" in texte:
            self.etat = "ECOUTE"
            self.dernier_message = "Je vous écoute..."

        elif (
            "reflexion en cours" in texte
            or "réflexion en cours" in texte
        ):
            self.etat = "REFLEXION"
            self.dernier_message = "Réflexion en cours..."

        elif ligne.startswith("VOUS :"):
            self.etat = "ECOUTE"
            self.dernier_message = ligne[:100]

        elif (
            ligne.startswith("JARVIS :")
            and "en attente de mon nom" in texte
        ):
            self.etat = "ATTENTE"
            self.dernier_message = "En attente de votre voix"

        elif (
            ligne.startswith("JARVIS :")
            and not any(mot in texte for mot in [
                "chargement",
                "disponible",
                "configure",
                "microphone",
                "ctrl+c",
                "mode mains libres",
                "dites mon nom"
            ])
        ):
            self.etat = "REPONSE"
            self.dernier_message = ligne[:100]

        if "dites mon nom pour commencer" in texte:
            self.etat = "ATTENTE"
            self.dernier_message = "Dites JARVIS pour commencer"

        self.update()

    def moteur_arrete(self, code, statut):
        self.etat = "ARRETE"
        self.dernier_message = (
            f"Moteur vocal arrêté - code {code}"
        )
        self.update()

    def animer(self):
        vitesse = {
            "ATTENTE": 1,
            "ECOUTE": 4,
            "ACTIVATION": 5,
            "REFLEXION": 7,
            "REPONSE": 3
        }.get(self.etat, 1)

        self.angle = (self.angle + vitesse) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.fillRect(
            self.rect(),
            QColor("#050D18")
        )

        # Centre du noyau légèrement décalé à gauche
        centre_x = self.width() // 2 - 100
        centre_y = self.height() // 2

        couleurs = {
            "ATTENTE": "#00CFFF",
            "ECOUTE": "#00FFAA",
            "ACTIVATION": "#00FFFF",
            "REFLEXION": "#FFB000",
            "REPONSE": "#00E5FF",
            "ERREUR": "#FF4444",
            "ARRETE": "#777777"
        }

        couleur = QColor(
            couleurs.get(self.etat, "#00CFFF")
        )

        painter.translate(centre_x, centre_y)

        # Anneaux lumineux
        for rayon in [120, 155, 190]:
            painter.setPen(QPen(couleur, 2))
            painter.setBrush(Qt.NoBrush)

            painter.drawEllipse(
                -rayon, -rayon,
                rayon * 2, rayon * 2
            )

        # Anneau animé
        painter.save()
        painter.rotate(self.angle)

        painter.setPen(QPen(couleur, 6))

        painter.drawArc(
            -175, -175, 350, 350,
            0, 110 * 16
        )

        painter.restore()

        # Noyau central
        painter.setBrush(QColor("#063D60"))
        painter.setPen(QPen(couleur, 3))

        painter.drawEllipse(
            -95, -95, 190, 190
        )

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
        painter.setPen(couleur)

        painter.drawText(
            -120, 30, 240, 40,
            Qt.AlignCenter,
            self.etat
        )

        painter.resetTransform()

        # En-tête
        painter.setPen(QColor("#00CFFF"))
        painter.setFont(
            QFont("Arial", 17, QFont.Bold)
        )

        painter.drawText(
            30, 45,
            "JARVIS - INTELLIGENCE ARTIFICIELLE"
        )

        painter.setFont(QFont("Arial", 11))
        painter.drawText(
            30, 80,
            "INTERFACE VISUELLE - VERSION 5 GAMING"
        )

        # Titre du panneau Gaming
        painter.setPen(QColor("#00E5FF"))
        painter.setFont(
            QFont("Arial", 15, QFont.Bold)
        )

        painter.drawText(
            950, 135,
            "GAMING CENTER"
        )

        # Dernier message
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Arial", 12))

        painter.drawText(
            30,
            self.height() - 75,
            self.width() - 60,
            55,
            Qt.AlignCenter | Qt.TextWordWrap,
            self.dernier_message
        )

    def closeEvent(self, event):
        if self.processus is not None:
            if self.processus.state() != QProcess.NotRunning:
                self.processus.terminate()

                if not self.processus.waitForFinished(2000):
                    self.processus.kill()
                    self.processus.waitForFinished(1000)

        event.accept()


app = QApplication(sys.argv)

fenetre = JarvisInterface()
fenetre.show()

sys.exit(app.exec())
