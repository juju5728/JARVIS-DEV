import sys
import os
import math
import datetime
import psutil

from PySide6.QtWidgets import QApplication, QWidget, QPushButton
from PySide6.QtCore import Qt, QTimer, QProcess
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QRadialGradient


class JarvisInterface(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('JARVIS - Interface V12 | STARK ULTIMATE HUD')
        self.resize(1480, 860)
        self.setMinimumSize(1200, 750)
        self.angle = 0.0
        self.phase = 0.0
        self.etat = 'DEMARRAGE'
        self.dernier_message = 'Initialisation de JARVIS...'
        self.historique = ''
        self.processus = None
        self.cpu = self.ram = self.ram_utilisee = self.ram_totale = 0.0
        self.disque = 0.0
        self.uptime = '---'
        self.gpu = 'Non disponible'
        self.anneau_secondaire = 0.0
        self.cpu_points = [0.0] * 48
        self.ram_points = [0.0] * 48
        self.conversations = []
        self.fermeture_en_cours = False
        applications = [
            ('STEAM', 'steam://open/main'),
            ('DISCORD', 'discord://'),
            ('EPIC GAMES', 'com.epicgames.launcher://'),
            ('FORTNITE', 'com.epicgames.launcher://apps/Fortnite?action=launch&silent=true'),
            ('BATTLE.NET', 'battlenet://'),
            ('WARZONE', 'battlenet://'),
        ]
        self.boutons = []
        for nom, lien in applications:
            bouton = QPushButton(nom, self)
            bouton.setStyleSheet('''
                QPushButton {background-color: #071D30; color: #00DFFF;
                    border: 1px solid #00CFFF; border-radius: 8px;
                    font-size: 14px; font-weight: bold;}
                QPushButton:hover {background-color: #005577; color: white;}
                QPushButton:pressed {background-color: #0088AA;}
            ''')
            bouton.clicked.connect(lambda checked=False, url=lien: self.ouvrir_application(url))
            self.boutons.append(bouton)
        self.positionner_boutons()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animer)
        self.timer.start(30)
        self.timer_systeme = QTimer(self)
        self.timer_systeme.timeout.connect(self.actualiser_systeme)
        self.timer_systeme.start(1000)
        self.actualiser_systeme()
        QTimer.singleShot(500, self.demarrer_jarvis)

    def positionner_boutons(self):
        x = self.width() - 270
        for index, bouton in enumerate(self.boutons):
            bouton.setGeometry(x, 175 + index * 65, 210, 48)

    def resizeEvent(self, event):
        self.positionner_boutons()
        super().resizeEvent(event)

    def ouvrir_application(self, lien):
        try:
            os.startfile(lien)
            self.dernier_message = 'Commande d’ouverture envoyée.'
        except OSError as erreur:
            self.dernier_message = 'Impossible d’ouvrir : ' + str(erreur)
        self.update()

    def actualiser_systeme(self):
        self.cpu = psutil.cpu_percent(interval=None)
        memoire = psutil.virtual_memory()
        self.ram = memoire.percent
        self.ram_utilisee = memoire.used / (1024 ** 3)
        self.ram_totale = memoire.total / (1024 ** 3)
        try:
            disque_racine = os.path.splitdrive(os.path.abspath(__file__))[0] + os.sep
            self.disque = psutil.disk_usage(disque_racine).percent
        except (OSError, ValueError):
            self.disque = 0.0
        secondes = max(0, int(datetime.datetime.now().timestamp() - psutil.boot_time()))
        self.uptime = f'{secondes // 3600} h {(secondes % 3600) // 60:02d} min'
        self.cpu_points = (self.cpu_points + [self.cpu])[-48:]
        self.ram_points = (self.ram_points + [self.ram])[-48:]
        self.update()

    def demarrer_jarvis(self):
        dossier = os.path.dirname(os.path.abspath(__file__))
        python = os.path.join(dossier, '.venv', 'Scripts', 'python.exe')
        moteur = os.path.join(dossier, 'jarvis-vocal-auto-v8.py')
        if not os.path.isfile(python):
            self.etat = 'ERREUR'
            self.dernier_message = 'Python du dossier .venv introuvable.'
            self.update()
            return
        if not os.path.isfile(moteur):
            self.etat = 'ERREUR'
            self.dernier_message = 'Moteur jarvis-vocal-auto-v8.py introuvable.'
            self.update()
            return
        if self.processus is not None and self.processus.state() != QProcess.NotRunning:
            return
        self.processus = QProcess(self)
        self.processus.setWorkingDirectory(dossier)
        self.processus.setProcessChannelMode(QProcess.MergedChannels)
        self.processus.readyReadStandardOutput.connect(self.lire_messages)
        self.processus.finished.connect(self.moteur_arrete)
        self.processus.errorOccurred.connect(self.erreur_processus)
        self.processus.start(python, ['-u', moteur])
        self.etat = 'CHARGEMENT'
        self.dernier_message = 'Chargement du moteur vocal V8...'
        self.update()

    def lire_messages(self):
        if self.processus is None:
            return
        donnees = bytes(self.processus.readAllStandardOutput()).decode('utf-8', errors='replace')
        self.historique += donnees
        lignes = self.historique.split('\n')
        self.historique = lignes.pop()
        for ligne in lignes:
            self.analyser_message(ligne.strip())

    def analyser_message(self, ligne):
        if not ligne:
            return
        print(ligne, flush=True)
        texte = ligne.lower()
        if ligne.startswith('VOUS :'):
            self.ajouter_conversation(ligne)
        elif (ligne.startswith('JARVIS :') and
              not any(mot in texte for mot in [
                  'chargement', 'disponible', 'configure', 'microphone',
                  'ctrl+c', 'mode mains libres', 'dites mon nom',
                  'activation detectee', 'activation détectée',
                  'en attente', 'reflexion en cours', 'réflexion en cours'
              ])):
            self.ajouter_conversation(ligne)
        if 'activation detectee' in texte or 'activation détectée' in texte:
            self.etat = 'ACTIVATION'
            self.dernier_message = 'Bonjour Monsieur'
        elif 'en attente de votre question' in texte:
            self.etat = 'ECOUTE'
            self.dernier_message = 'Je vous écoute...'
        elif 'reflexion en cours' in texte or 'réflexion en cours' in texte:
            self.etat = 'REFLEXION'
            self.dernier_message = 'Réflexion en cours...'
        elif ligne.startswith('VOUS :'):
            self.etat = 'ECOUTE'
            self.dernier_message = ligne[:140]
        elif 'dites mon nom pour commencer' in texte or 'en attente de mon nom' in texte:
            self.etat = 'ATTENTE'
            self.dernier_message = 'Dites JARVIS pour commencer'
        elif ligne.startswith('JARVIS :') and not any(mot in texte for mot in [
            'chargement', 'disponible', 'configure', 'microphone',
            'ctrl+c', 'mode mains libres', 'dites mon nom'
        ]):
            self.etat = 'REPONSE'
            self.dernier_message = ligne[:140]
        self.update()

    def ajouter_conversation(self, ligne):
        # Historique temporaire : rien n'est écrit sur disque.
        self.conversations.append(ligne.replace('\ufffd', 'é')[:110])
        self.conversations = self.conversations[-4:]

    def dessiner_graphique(self, painter, x, y, largeur, hauteur, donnees, couleur, titre):
        painter.save()
        painter.setPen(QColor('#67DFFF'))
        painter.setFont(QFont('Consolas', 9, QFont.Bold))
        painter.drawText(x, y - 9, titre)
        painter.fillRect(x, y, largeur, hauteur, QColor(5, 28, 46, 190))
        painter.setPen(QPen(QColor(0, 180, 220, 55), 1))
        for i in range(1, 4):
            gy = y + int(i * hauteur / 4)
            painter.drawLine(x, gy, x + largeur, gy)
        if len(donnees) > 1:
            painter.setPen(QPen(QColor(couleur), 2))
            for i in range(1, len(donnees)):
                x1 = x + round((i - 1) * (largeur - 1) / (len(donnees) - 1))
                x2 = x + round(i * (largeur - 1) / (len(donnees) - 1))
                y1 = y + hauteur - round(max(0, min(100, donnees[i - 1])) * hauteur / 100)
                y2 = y + hauteur - round(max(0, min(100, donnees[i])) * hauteur / 100)
                painter.drawLine(x1, y1, x2, y2)
        painter.restore()

    def erreur_processus(self, erreur):
        self.etat = 'ERREUR'
        self.dernier_message = 'Erreur de lancement du moteur vocal : ' + str(erreur)
        self.update()

    def moteur_arrete(self, code, statut):
        if self.historique.strip():
            self.analyser_message(self.historique.strip())
            self.historique = ''
        self.etat = 'ARRETE'
        self.dernier_message = f'Moteur vocal arrêté (code {code}).'
        self.update()

    def animer(self):
        vitesse = {
            'ATTENTE': 0.7, 'ECOUTE': 3.2, 'ACTIVATION': 4.0,
            'REFLEXION': 5.5, 'REPONSE': 2.5,
        }.get(self.etat, 1.0)
        self.angle = (self.angle + vitesse) % 360
        self.phase += 0.075
        self.anneau_secondaire = (self.anneau_secondaire - 0.4 - vitesse * 0.3) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor('#050D18'))
        couleur = QColor({
            'ATTENTE': '#00CFFF', 'ECOUTE': '#FF9C2B',
            'ACTIVATION': '#00FFFF', 'REFLEXION': '#B76DFF',
            'REPONSE': '#35F5A1', 'ERREUR': '#FF4444',
            'ARRETE': '#777777',
        }.get(self.etat, '#00CFFF'))
        cx = self.width() // 2 - 30
        cy = self.height() // 2 - 10
        painter.save()
        painter.translate(cx, cy)
        pulse = 1.0 + 0.045 * math.sin(self.phase)
        halo = QRadialGradient(0, 0, 235)
        halo_start = QColor(couleur)
        halo_start.setAlpha(48)
        halo.setColorAt(0.0, halo_start)
        halo.setColorAt(0.6, QColor(0, 30, 50, 20))
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(-235, -235, 470, 470)
        painter.setBrush(Qt.NoBrush)
        for rayon, epaisseur, alpha in [(120, 2, 230), (155, 2, 180), (190, 2, 140), (220, 1, 85)]:
            anneau = QColor(couleur)
            anneau.setAlpha(alpha)
            painter.setPen(QPen(anneau, epaisseur))
            painter.drawEllipse(-rayon, -rayon, rayon * 2, rayon * 2)
        # Balises de télémétrie qui scintillent autour du coeur.
        painter.save()
        painter.rotate(self.angle * 0.11)
        for i in range(12):
            painter.save()
            painter.rotate(i * 30)
            lueur = QColor(couleur)
            lueur.setAlpha(int(95 + 75 * (1 + math.sin(self.phase + i)) / 2))
            painter.setPen(Qt.NoPen)
            painter.setBrush(lueur)
            painter.drawEllipse(-2, -280, 4, 4)
            painter.restore()
        painter.restore()
        # Graduation holographique : 72 repères répartis autour du noyau.
        painter.save()
        painter.rotate(self.anneau_secondaire * 0.55)
        for i in range(72):
            painter.save()
            painter.rotate(i * 5)
            teinte = QColor(couleur)
            teinte.setAlpha(185 if i % 6 == 0 else 70)
            painter.setPen(QPen(teinte, 2 if i % 6 == 0 else 1))
            debut = 228 if i % 6 == 0 else 235
            painter.drawLine(0, -debut, 0, -244)
            painter.restore()
        painter.restore()

        # Points lumineux orbitaux indépendants du noyau.
        painter.save()
        painter.rotate(self.anneau_secondaire)
        for i in range(8):
            painter.save()
            painter.rotate(i * 45)
            point = QColor(couleur)
            point.setAlpha(170 if i % 2 == 0 else 80)
            painter.setPen(Qt.NoPen)
            painter.setBrush(point)
            painter.drawEllipse(-3, -289, 6, 6)
            painter.restore()
        painter.restore()
        # Segments indépendants, dans les deux sens.
        for rayon, vitesse, segments in [
            (252, self.angle * 0.33, 12),
            (266, self.anneau_secondaire * 0.5, 16),
        ]:
            painter.save()
            painter.rotate(vitesse)
            nuance = QColor(couleur)
            nuance.setAlpha(125 if rayon == 252 else 65)
            painter.setPen(QPen(nuance, 2, Qt.SolidLine, Qt.RoundCap))
            for i in range(segments):
                depart = int((i * 360 / segments) * 16)
                longueur = int((360 / segments * 0.42) * 16)
                painter.drawArc(-rayon, -rayon, 2 * rayon, 2 * rayon,
                                depart, longueur)
            painter.restore()

        for rayon, largeur, etendue, rotation in [
            (175, 6, 95, self.angle),
            (204, 4, 70, -self.angle * 0.7),
            (143, 4, 80, self.angle * 1.3),
        ]:
            painter.save()
            painter.rotate(rotation)
            painter.setPen(QPen(couleur, largeur, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(-rayon, -rayon, 2 * rayon, 2 * rayon, 0, int(etendue * 16))
            painter.drawArc(-rayon, -rayon, 2 * rayon, 2 * rayon, 180 * 16, int(etendue * 16))
            painter.restore()
        rayon_coeur = int(96 * pulse)
        coeur = QRadialGradient(-22, -22, rayon_coeur * 1.7)
        centre = QColor(couleur)
        centre.setAlpha(130)
        coeur.setColorAt(0.0, centre)
        coeur.setColorAt(0.6, QColor('#092B43'))
        coeur.setColorAt(1.0, QColor('#03111E'))
        painter.setBrush(coeur)
        painter.setPen(QPen(couleur, 3))
        painter.drawEllipse(-rayon_coeur, -rayon_coeur, 2 * rayon_coeur, 2 * rayon_coeur)
        painter.setPen(QColor('#FFFFFF'))
        painter.setFont(QFont('Arial', 23, QFont.Bold))
        painter.drawText(-110, -30, 220, 60, Qt.AlignCenter, 'J.A.R.V.I.S')
        painter.setFont(QFont('Arial', 12, QFont.Bold))
        painter.setPen(couleur)
        painter.drawText(-120, 28, 240, 40, Qt.AlignCenter, self.etat)
        painter.restore()
        # Éléments HUD autour du noyau (coordonnées écran).
        painter.setPen(QPen(QColor(0, 207, 255, 85), 1))
        centre_x = self.width() // 2 - 30
        centre_y = self.height() // 2 - 10
        for sens in (-1, 1):
            x0 = centre_x + sens * 292
            x1 = centre_x + sens * 330
            painter.drawLine(x0, centre_y - 100, x1, centre_y - 100)
            painter.drawLine(x1, centre_y - 100, x1, centre_y - 65)
            painter.drawLine(x0, centre_y + 100, x1, centre_y + 100)
            painter.drawLine(x1, centre_y + 100, x1, centre_y + 65)
        painter.setFont(QFont('Consolas', 10))
        painter.setPen(QColor('#68DFFF'))
        painter.drawText(centre_x - 140, centre_y + 303, 280, 24,
                         Qt.AlignCenter, 'ARC CORE  //  ULTIMATE ONLINE')

        painter.setPen(QColor('#00CFFF'))
        painter.setFont(QFont('Arial', 17, QFont.Bold))
        painter.drawText(30, 45, 'JARVIS - INTELLIGENCE ARTIFICIELLE')
        painter.setFont(QFont('Arial', 11))
        painter.drawText(30, 80, 'STARK ULTIMATE HUD - INTERFACE V12')
        maintenant = datetime.datetime.now()
        painter.setFont(QFont('Arial', 22, QFont.Bold))
        painter.drawText(30, 155, maintenant.strftime('%H:%M:%S'))
        painter.setFont(QFont('Arial', 11))
        painter.drawText(30, 185, maintenant.strftime('%d/%m/%Y'))
        painter.setFont(QFont('Arial', 15, QFont.Bold))
        painter.drawText(30, 265, 'SYSTEME PC')
        painter.setFont(QFont('Arial', 12))
        painter.drawText(30, 310, f'PROCESSEUR : {self.cpu:.1f} %')
        painter.drawText(30, 350, f'RAM : {self.ram:.1f} %')
        painter.drawText(30, 390, f'{self.ram_utilisee:.1f} / {self.ram_totale:.1f} Go')
        # Graphiques de performance : 48 dernières mesures, une par seconde.
        self.dessiner_graphique(painter, 30, 438, 260, 58,
                               self.cpu_points, '#00DFFF', 'CPU // 48 S')
        self.dessiner_graphique(painter, 30, 533, 260, 58,
                               self.ram_points, '#35F5A1', 'RAM // 48 S')
        # Historique de conversation affiché localement, limité aux dernières lignes.
        painter.setPen(QColor('#00CFFF'))
        painter.setFont(QFont('Consolas', 10, QFont.Bold))
        painter.drawText(30, 632, 'CONVERSATION // DIRECT')
        painter.setFont(QFont('Consolas', 9))
        for i, ligne in enumerate(self.conversations[-4:]):
            painter.setPen(QColor('#35F5A1') if ligne.startswith('JARVIS :')
                           else QColor('#D4F6FF'))
            texte_court = (ligne[:43] + '...') if len(ligne) > 46 else ligne
            painter.drawText(30, 654 + i * 20, 310, 18,
                             Qt.AlignLeft | Qt.AlignVCenter, texte_court)
        # Télémétrie additionnelle : informations accessibles sans pilote GPU.
        panneau_x = self.width() - 270
        painter.setPen(QColor('#00CFFF'))
        painter.setFont(QFont('Consolas', 10, QFont.Bold))
        painter.drawText(panneau_x, 605, 'SYSTEME // TELEMETRIE')
        painter.setFont(QFont('Consolas', 9))
        painter.setPen(QColor('#A8EFFF'))
        painter.drawText(panneau_x, 632, f'DISQUE : {self.disque:.0f} % utilise')
        painter.drawText(panneau_x, 655, f'ACTIVITE : {self.uptime}')
        painter.drawText(panneau_x, 678, 'GPU : mesure non active')
        painter.setPen(QColor('#00CFFF'))
        painter.setFont(QFont('Arial', 15, QFont.Bold))
        painter.drawText(self.width() - 270, 140, 'GAMING CENTER')
        painter.setPen(QColor('#FFFFFF'))
        painter.setFont(QFont('Arial', 12))
        painter.drawText(30, self.height() - 75, self.width() - 60, 55,
                         Qt.AlignCenter | Qt.TextWordWrap, self.dernier_message)
        painter.end()

    def closeEvent(self, event):
        self.fermeture_en_cours = True
        if self.processus is not None and self.processus.state() != QProcess.NotRunning:
            self.processus.terminate()
            if not self.processus.waitForFinished(2000):
                self.processus.kill()
                self.processus.waitForFinished(1000)
        event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    fenetre = JarvisInterface()
    fenetre.show()
    sys.exit(app.exec())
