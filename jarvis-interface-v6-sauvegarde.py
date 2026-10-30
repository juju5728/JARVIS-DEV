
import sys
import os
import datetime
import psutil

from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from PySide6.QtCore import Qt, QTimer, QProcess
from PySide6.QtGui import QPainter, QColor, QPen, QFont


class JarvisInterface(QWidget):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("JARVIS - Interface V6")
        self.resize(1350, 800)
        self.setMinimumSize(1200, 750)

        self.angle = 0
        self.etat = "DEMARRAGE"
        self.dernier_message = "Initialisation de JARVIS..."
        self.historique = ""
        self.processus = None

        self.cpu = 0
        self.ram = 0
        self.ram_utilisee = 0
        self.ram_totale = 0

        applications = [
            ("STEAM", "steam://open/main"),
            ("DISCORD", "discord://"),
            ("EPIC GAMES", "com.epicgames.launcher://"),
            (
                "FORTNITE",
                "com.epicgames.launcher://apps/Fortnite?action=launch&silent=true"
            ),
            ("BATTLE.NET", "battlenet://"),
            ("WARZONE", "battlenet://")
        ]

        for index, (nom, lien) in enumerate(applications):
            bouton = QPushButton(nom, self)

            bouton.setGeometry(
                1080, 175 + index * 65, 210, 48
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

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animer)
        self.timer.start(30)

        self.timer_systeme = QTimer(self)
        self.timer_systeme.timeout.connect(
            self.actualiser_systeme
        )
        self.timer_systeme.start(1000)

        self.actualiser_systeme()

        QTimer.singleShot(500, self.demarrer_jarvis)

    def ouvrir_application(self, lien):
        try:
            os.startfile(lien)
            self.dernier_message = "Commande d'ouverture envoyée."
        except OSError as erreur:
            self.dernier_message = (
                "Impossible d'ouvrir : " + str(erreur)
            )

        self.update()

    def actualiser_systeme(self):
        self.cpu = psutil.cpu_percent(interval=None)

        memoire = psutil.virtual_memory()
        self.ram = memoire.percent
        self.ram_utilisee = memoire.used / (1024 ** 3)
        self.ram_totale = memoire.total / (1024 ** 3)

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
            python, ["-u", moteur]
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
            self.rect(), QColor("#050D18")
        )

        couleur = QColor({
            "ATTENTE": "#00CFFF",
            "ECOUTE": "#00FFAA",
            "ACTIVATION": "#00FFFF",
            "REFLEXION": "#FFB000",
            "REPONSE": "#00E5FF",
            "ERREUR": "#FF4444",
            "ARRETE": "#777777"
        }.get(self.etat, "#00CFFF"))

        # Noyau central
        cx = self.width() // 2 - 80
        cy = self.height() // 2

        painter.translate(cx, cy)

        for rayon in [120, 155, 190]:
            painter.setPen(QPen(couleur, 2))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(
                -rayon, -rayon, rayon * 2, rayon * 2
            )

        painter.save()
        painter.rotate(self.angle)
        painter.setPen(QPen(couleur, 6))
        painter.drawArc(
            -175, -175, 350, 350,
            0, 110 * 16
        )
        painter.restore()

        painter.setBrush(QColor("#063D60"))
        painter.setPen(QPen(couleur, 3))
        painter.drawEllipse(-95, -95, 190, 190)

        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Arial", 25, QFont.Bold))
        painter.drawText(
            -100, -30, 200, 60,
            Qt.AlignCenter, "J.A.R.V.I.S"
        )

        painter.setFont(QFont("Arial", 12))
        painter.setPen(couleur)
        painter.drawText(
            -120, 30, 240, 40,
            Qt.AlignCenter, self.etat
        )

        painter.resetTransform()

        # Titres
        painter.setPen(QColor("#00CFFF"))
        painter.setFont(QFont("Arial", 17, QFont.Bold))
        painter.drawText(
            30, 45,
            "JARVIS - INTELLIGENCE ARTIFICIELLE"
        )

        painter.setFont(QFont("Arial", 11))
        painter.drawText(
            30, 80,
            "INTERFACE VISUELLE - VERSION 6"
        )

        # Horloge
        maintenant = datetime.datetime.now()

        painter.setFont(QFont("Arial", 22, QFont.Bold))
        painter.drawText(
            30, 155,
            maintenant.strftime("%H:%M:%S")
        )

        painter.setFont(QFont("Arial", 11))
        painter.drawText(
            30, 185,
            maintenant.strftime("%d/%m/%Y")
        )

        # Panneau PC
        painter.setFont(QFont("Arial", 15, QFont.Bold))
        painter.drawText(
            30, 265,
            "SYSTEME PC"
        )

        painter.setFont(QFont("Arial", 12))

        painter.drawText(
            30, 310,
            f"PROCESSEUR : {self.cpu:.1f} %"
        )

        painter.drawText(
            30, 350,
            f"RAM : {self.ram:.1f} %"
        )

        painter.drawText(
            30, 390,
            f"{self.ram_utilisee:.1f} / "
            f"{self.ram_totale:.1f} Go"
        )

        # Panneau Gaming
        painter.setFont(QFont("Arial", 15, QFont.Bold))
        painter.drawText(
            1080, 140,
            "GAMING CENTER"
        )

        # Message vocal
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
