import sys
import os
import math
import datetime
import unicodedata
import psutil

from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from PySide6.QtCore import Qt, QTimer, QProcess, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QRadialGradient


class JarvisInterface(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('JARVIS - Interface V7 - Noyau anime')
        self.resize(1350, 800)
        self.setMinimumSize(1200, 750)

        self.angle = 0.0
        self.phase = 0.0
        self.etat = 'DEMARRAGE'
        self.dernier_message = 'Initialisation de JARVIS...'
        self.historique = ''
        self.processus = None
        self.cpu = 0.0
        self.ram = 0.0
        self.ram_utilisee = 0.0
        self.ram_totale = 0.0

        applications = [
            ('STEAM', 'steam://open/main'),
            ('DISCORD', 'discord://'),
            ('EPIC GAMES', 'com.epicgames.launcher://'),
            ('FORTNITE', 'com.epicgames.launcher://apps/Fortnite?action=launch&silent=true'),
            ('BATTLE.NET', 'battlenet://'),
            ('WARZONE', 'battlenet://'),
        ]
        for index, (nom, lien) in enumerate(applications):
            bouton = QPushButton(nom, self)
            bouton.setGeometry(1080, 175 + index * 65, 210, 48)
            bouton.setStyleSheet('''
                QPushButton { background-color: #071D30; color: #00DFFF;
                    border: 1px solid #00CFFF; border-radius: 8px;
                    font-size: 14px; font-weight: bold; }
                QPushButton:hover { background-color: #005577; color: white; }
                QPushButton:pressed { background-color: #0088AA; }
            ''')
            bouton.clicked.connect(
                lambda checked=False, url=lien: self.ouvrir_application(url)
            )

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animer)
        self.timer.start(30)

        self.timer_systeme = QTimer(self)
        self.timer_systeme.timeout.connect(self.actualiser_systeme)
        self.timer_systeme.start(1000)
        self.actualiser_systeme()
        QTimer.singleShot(500, self.demarrer_jarvis)

    def ouvrir_application(self, lien):
        try:
            os.startfile(lien)
            self.dernier_message = "Commande d'ouverture envoyee."
        except OSError as erreur:
            self.dernier_message = 'Impossible d ouvrir : ' + str(erreur)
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
        python = os.path.join(dossier, '.venv', 'Scripts', 'python.exe')
        moteur = os.path.join(dossier, 'jarvis-vocal-auto-v8.py')
        if not os.path.isfile(python):
            self.etat = 'ERREUR'
            self.dernier_message = 'Python introuvable dans .venv'
            self.update()
            return
        if not os.path.isfile(moteur):
            self.etat = 'ERREUR'
            self.dernier_message = 'Moteur vocal V8 introuvable'
            self.update()
            return
        self.processus = QProcess(self)
        self.processus.setWorkingDirectory(dossier)
        self.processus.setProcessChannelMode(QProcess.MergedChannels)
        self.processus.readyReadStandardOutput.connect(self.lire_messages)