import sys
import codecs
import os
import math
import datetime
import psutil
import json
import urllib.request
import re
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtWidgets import QApplication, QWidget, QPushButton, QPlainTextEdit
from PySide6.QtCore import Qt, QTimer, QProcess, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QRadialGradient


def lire_capteurs_gpu():
    """Lit uniquement le serveur local de LibreHardwareMonitor (port 8085)."""
    url = 'http://127.0.0.1:8085/data.json'
    with urllib.request.urlopen(url, timeout=0.65) as reponse:
        donnees = json.load(reponse)

    def nettoyer_valeur(valeur):
        if valeur is None or str(valeur).strip() in ('', '-'):
            return None
        match = re.search(r'-?\d+(?:[.,]\d+)?', str(valeur).replace(' ', ''))
        return float(match.group().replace(',', '.')) if match else None

    capteurs = []
    def parcourir(noeud, chemin=()):
        if isinstance(noeud, list):
            for element in noeud:
                parcourir(element, chemin)
        elif isinstance(noeud, dict):
            nom = str(noeud.get('Text', ''))
            identifiant = str(noeud.get('SensorId', '') or noeud.get('id', ''))
            courant = chemin + (nom,)
            if 'Value' in noeud and (nom or identifiant):
                capteurs.append((courant, identifiant.lower(), nettoyer_valeur(noeud['Value'])))
            parcourir(noeud.get('Children', []), courant)
    parcourir(donnees)

    capteurs_gpu = [(p, ident, valeur) for p, ident, valeur in capteurs
                    if any('rx 9070' in nom.lower() for nom in p)
                    or '/amdgpu/' in ident or '/gpu-amd/' in ident]
    if not capteurs_gpu:
        raise ValueError('RX 9070 absente des donnees du serveur local')

    def choisir(categorie, noms):
        for nom_recherche in noms:
            for chemin, ident, valeur in capteurs_gpu:
                if valeur is None:
                    continue
                nom = chemin[-1].lower()
                parents = ' '.join(chemin[:-1]).lower()
                if nom == nom_recherche.lower() and categorie in parents:
                    return valeur
        return None

    # Les noms correspondent aux capteurs affiches dans LibreHardwareMonitor.
    temperature = choisir('temperatures', ['GPU Core', 'GPU Hot Spot', 'GPU Memory'])
    hotspot = choisir('temperatures', ['GPU Hot Spot'])
    puissance = choisir('powers', ['GPU Package', 'GPU Power'])
    charge = choisir('load', ['GPU Core', 'D3D 3D'])
    vram = choisir('data', ['GPU Memory Used', 'D3D Dedicated Memory Used'])
    vram_totale = choisir('data', ['GPU Memory Total', 'D3D Dedicated Memory Total'])
    return dict(temperature=temperature, hotspot=hotspot, puissance=puissance,
                charge=charge, vram=vram, vram_totale=vram_totale)


class JarvisInterface(QWidget):
    gpu_recu = Signal(object)

    def __init__(self):
        super().__init__()
        self.setWindowTitle('JARVIS - Interface V36 | STARK CONVERSATION HUD')
        self.resize(1480, 930)
        self.setMinimumSize(1200, 900)
        self.angle = 0.0
        self.phase = 0.0
        self.etat = 'DEMARRAGE'
        self.dernier_message = 'Initialisation de JARVIS...'
        self.historique = ''
        self.decodeur_sortie = codecs.getincrementaldecoder('utf-8')(errors='replace')
        self.processus = None
        self.processus_business = None
        self.cpu = self.ram = self.ram_utilisee = self.ram_totale = 0.0
        self.disque = 0.0
        self.uptime = '---'
        self.gpu = 'Connexion capteurs en attente'
        self.gpu_mesures = {}
        self.gpu_points = [0.0] * 48
        self.gpu_executor = ThreadPoolExecutor(max_workers=1)
        self.gpu_tache = None
        self.gpu_recu.connect(self.recevoir_gpu)
        self.timer_gpu = QTimer(self)
        self.timer_gpu.timeout.connect(self.actualiser_gpu)
        self.timer_gpu.start(2000)
        QTimer.singleShot(1500, self.actualiser_gpu)
        self.anneau_secondaire = 0.0
        self.cpu_points = [0.0] * 48
        self.ram_points = [0.0] * 48
        self.conversations = []
        self.journal = QPlainTextEdit(self)
        self.journal.setReadOnly(True)
        self.journal.setUndoRedoEnabled(False)
        self.journal.document().setMaximumBlockCount(250)
        self.journal.setFrameStyle(0)
        self.journal.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.journal.setStyleSheet("""
            QPlainTextEdit {
                background: #071A2A; color: #D9F6FF;
                border: 0px; font: 10pt Consolas;
                selection-background-color: #005C76;
            }
            QScrollBar:vertical { background: #081B2A; width: 9px; }
            QScrollBar::handle:vertical { background: #167AA0; border-radius: 4px; min-height: 20px; }
        """)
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
        self.business_bouton = QPushButton('JARVIS BUSINESS', self)
        self.business_bouton.setStyleSheet('''QPushButton {background:#08372E; color:#66FFCC; border:1px solid #42D9B0;
                border-radius:8px; font-size:13px; font-weight:bold;}
                QPushButton:hover {background:#106852;}''')
        self.business_bouton.clicked.connect(self.lancer_business)
        self.positionner_boutons()
        self.positionner_journal()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animer)
        self.timer.start(30)
        self.timer_systeme = QTimer(self)
        self.timer_systeme.timeout.connect(self.actualiser_systeme)
        self.timer_systeme.start(1000)
        self.actualiser_systeme()
        QTimer.singleShot(500, self.demarrer_jarvis)

    def lancer_business(self):
        """Démarre Business V32 avec le même Python que l'interface centrale."""
        dossier = os.path.dirname(os.path.abspath(__file__))
        script = os.path.join(dossier, 'jarvis-business-v32.py')
        if not os.path.isfile(script):
            self.dernier_message = 'Business V32 introuvable : vérifie jarvis-business-v32.py.'
            self.update()
            return
        if self.processus_business is not None and self.processus_business.state() != QProcess.NotRunning:
            self.dernier_message = 'JARVIS Business V32 est déjà ouvert.'
            self.update()
            return
        self.processus_business = QProcess(self)
        self.processus_business.setWorkingDirectory(dossier)
        self.processus_business.setProcessChannelMode(QProcess.MergedChannels)
        self.processus_business.readyReadStandardOutput.connect(self.lire_erreurs_business)
        self.processus_business.errorOccurred.connect(self.erreur_business)
        self.processus_business.start(sys.executable, [script])
        if self.processus_business.waitForStarted(1500):
            self.dernier_message = 'Ouverture de JARVIS Business V32...'
        else:
            self.dernier_message = 'Business V32 ne démarre pas : vérifie la console et Python.'
        self.update()

    def lire_erreurs_business(self):
        if self.processus_business is None:
            return
        sortie = bytes(self.processus_business.readAllStandardOutput()).decode('utf-8', errors='replace')
        if sortie.strip():
            print('[BUSINESS]', sortie.strip(), flush=True)

    def erreur_business(self, erreur):
        self.dernier_message = 'Erreur lancement Business : ' + str(erreur)
        self.update()

    def positionner_boutons(self):
        x = self.width() - 270
        for index, bouton in enumerate(self.boutons):
            bouton.setGeometry(x, 175 + index * 65, 210, 48)
        if hasattr(self, 'business_bouton'):
            self.business_bouton.setGeometry(x, 548, 210, 40)

    def positionner_journal(self):
        # Position dans le panneau gauche, mise a l'echelle comme le HUD.
        sx, sy = self.width() / 1480.0, self.height() / 930.0
        self.journal.setGeometry(round(38*sx), round(674*sy), round(259*sx), round(163*sy))

    def resizeEvent(self, event):
        self.positionner_boutons()
        if hasattr(self, 'journal'):
            self.positionner_journal()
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

    def actualiser_gpu(self):
        # Ne jamais bloquer l'interface ni le moteur vocal en cas d'absence du serveur.
        if self.fermeture_en_cours:
            return
        if self.gpu_tache is not None and not self.gpu_tache.done():
            return
        self.gpu_tache = self.gpu_executor.submit(lire_capteurs_gpu)
        self.gpu_tache.add_done_callback(self.transmettre_gpu)

    def transmettre_gpu(self, tache):
        try:
            resultat = tache.result()
        except Exception:
            resultat = None
        if not self.fermeture_en_cours:
            self.gpu_recu.emit(resultat)

    def recevoir_gpu(self, mesures):
        if mesures is None:
            self.gpu = 'Capteurs indisponibles (port 8085)'
            self.gpu_mesures = {}
        else:
            self.gpu = 'RX 9070 connectee'
            self.gpu_mesures = mesures
            if mesures.get('charge') is not None:
                self.gpu_points = (self.gpu_points + [mesures['charge']])[-48:]
        self.update()

    @staticmethod
    def valeur_gpu(valeur, unite='', decimales=1):
        if valeur is None:
            return '--'
        return f'{valeur:.{decimales}f}{unite}'

    def demarrer_jarvis(self):
        dossier = os.path.dirname(os.path.abspath(__file__))
        python = os.path.join(dossier, '.venv', 'Scripts', 'python.exe')
        moteur = os.path.join(dossier, 'jarvis-vocal-auto-v30-business.py')
        if not os.path.isfile(python):
            self.etat = 'ERREUR'
            self.dernier_message = 'Python du dossier .venv introuvable.'
            self.update()
            return
        if not os.path.isfile(moteur):
            self.etat = 'ERREUR'
            self.dernier_message = 'Moteur vocal V26 introuvable.'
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
        self.dernier_message = 'Chargement du moteur vocal V22...'
        self.update()

    def lire_messages(self):
        if self.processus is None:
            return
        donnees = self.decodeur_sortie.decode(bytes(self.processus.readAllStandardOutput()))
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
            # Commande vocale ciblée : ne lance rien pour une simple mention de Business.
            commande = texte.split('vous :', 1)[-1].strip()
            # Même intention stricte que dans le moteur vocal ; accepte « ouvres ».
            mots = re.sub(r'[^a-z0-9 ]', ' ', commande.replace('é','e').replace('è','e'))
            mots = re.sub(r'\s+', ' ', mots).strip()
            interdit = re.search(r'\b(comment|pourquoi|conseil|creer|monter|developper|qu est ce|est ce que)\b', mots)
            ordre = re.fullmatch(
                r'(?:(?:s il te plait|stp) )?'
                r'(?:ouvre|ouvres|ouvrir|lance|lances|lancer|demarre|demarres|demarrer|affiche|affiches|active|actives) '
                r'(?:(?:moi|le|la|mon|notre) )*'
                r'(?:(?:logiciel|application|module|assistant) )?'
                r'(?:(?:jarvis) )?(?:business|bizness)'
                r'(?: s il te plait| stp)?', mots)
            raccourci = mots in {"business", "bizness", "jarvis business", "module business", "assistant business"}
            if (ordre or raccourci) and not interdit:
                self.lancer_business()
        elif (ligne.startswith('JARVIS :') and
              not any(mot in texte for mot in [
                  'chargement', 'disponible', 'configure', 'microphone',
                  'ctrl+c', 'mode mains libres', 'dites mon nom',
                  'activation detectee', 'activation détectée',
                  'en attente', 'conversation active', 'reflexion en cours', 'réflexion en cours'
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
        elif 'conversation active' in texte:
            self.etat = 'ECOUTE'
            self.dernier_message = 'Conversation active : je vous ecoute'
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
        self.conversations.append(ligne)
        self.conversations = self.conversations[-250:]
        barre = self.journal.verticalScrollBar()
        au_bas = barre.value() >= barre.maximum() - 8
        self.journal.appendPlainText(ligne)
        self.journal.appendPlainText('')
        if au_bas:
            barre.setValue(barre.maximum())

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
        painter.fillRect(self.rect(), QColor('#030B16'))
        # Mise à l'échelle uniforme : toutes les zones conservent leur place.
        painter.save()
        sx, sy = self.width() / 1480.0, self.height() / 930.0
        painter.scale(sx, sy)

        cyan = QColor('#00D9FF')
        dim = QColor('#649BB3')
        white = QColor('#DAF7FF')
        active = QColor({
            'ECOUTE': '#FFB447', 'ACTIVATION': '#00FAFF',
            'REFLEXION': '#BC86FF', 'REPONSE': '#48F5B5',
            'ERREUR': '#FF5266', 'ATTENTE': '#00D9FF'
        }.get(self.etat, '#00D9FF'))

        def text(x, y, content, size=11, color=None, bold=False):
            painter.setPen(color or white)
            painter.setFont(QFont('Consolas', size, QFont.Bold if bold else QFont.Normal))
            painter.drawText(int(x), int(y), str(content))

        def panel(x, y, w, h, label):
            painter.setPen(QPen(QColor('#12435B'), 1))
            painter.setBrush(QColor('#071A2A'))
            painter.drawRoundedRect(x, y, w, h, 12, 12)
            painter.setPen(QPen(cyan, 2))
            painter.drawLine(x + 13, y + 17, x + 65, y + 17)
            text(x + 14, y + 39, label, 10, cyan, True)

        # Header
        text(30, 51, 'J.A.R.V.I.S   /   STARK SYSTEMS', 19, cyan, True)
        text(30, 78, 'CONVERSATION HUD  //  V36', 10, dim)
        text(1187, 51, datetime.datetime.now().strftime('%H:%M:%S'), 21, cyan, True)
        text(1187, 75, datetime.datetime.now().strftime('%d/%m/%Y'), 10, dim)
        painter.setPen(QPen(QColor('#15506B'), 1))
        painter.drawLine(28, 94, 1452, 94)

        # Left telemetry: dedicated area; no central overlap.
        panel(24, 115, 290, 246, 'SYSTEME / TEMPS REEL')
        text(42, 178, f'CPU         {self.cpu:5.1f} %', 13, white, True)
        text(42, 221, f'RAM         {self.ram:5.1f} %', 13, white, True)
        text(42, 245, f'{self.ram_utilisee:.1f} / {self.ram_totale:.1f} Go', 10, dim)
        text(42, 290, f'DISQUE      {self.disque:5.1f} %', 12, white)
        text(42, 333, f'UPTIME  {self.uptime}', 9, dim)
        panel(24, 374, 290, 236, 'PERFORMANCES / HISTORIQUE')
        self.dessiner_graphique(painter, 44, 447, 246, 49, self.cpu_points, '#00D9FF', 'CPU // 48 S')
        self.dessiner_graphique(painter, 44, 545, 246, 46, self.ram_points, '#42E9BB', 'RAM // 48 S')
        panel(24, 625, 290, 229, 'CONVERSATION / DIRECT')
        # Historique rendu par QPlainTextEdit : texte complet et défilement.
        # Le widget est positionné dans le panneau, au-dessus du dessin.

        # Central arc reactor. Controls reflect actual engine states.
        cx, cy = 734, 432
        painter.save()
        painter.translate(cx, cy)
        glow = QRadialGradient(0, 0, 290)
        center = QColor(active); center.setAlpha(65)
        glow.setColorAt(0, center)
        glow.setColorAt(0.42, QColor('#062C49'))
        glow.setColorAt(1, QColor(3, 11, 22, 0))
        painter.setPen(Qt.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(-285, -285, 570, 570)
        painter.setBrush(Qt.NoBrush)
        for radius, alpha in [(118, 235), (152, 160), (204, 110), (246, 75)]:
            c=QColor(active); c.setAlpha(alpha)
            painter.setPen(QPen(c, 2))
            painter.drawEllipse(-radius, -radius, 2*radius, 2*radius)
        for radius, speed, n, sweep in [(180, self.angle, 10, 18),
                                        (218, -self.angle*.65, 14, 12),
                                        (258, self.anneau_secondaire, 18, 8)]:
            painter.save()
            painter.rotate(speed)
            painter.setPen(QPen(active, 3 if radius == 180 else 2, Qt.SolidLine, Qt.RoundCap))
            for k in range(n):
                painter.drawArc(-radius,-radius,2*radius,2*radius,
                                int(k*360/n*16),int(sweep*16))
            painter.restore()
        painter.save()
        painter.rotate(-self.anneau_secondaire * .4)
        for k in range(72):
            painter.save(); painter.rotate(k*5)
            painter.setPen(QPen(QColor('#187CA0'), 2 if k%6==0 else 1))
            painter.drawLine(0,-269 if k%6==0 else -276,0,-284)
            painter.restore()
        painter.restore()
        rad = 99 + int(3 * math.sin(self.phase))
        inner = QRadialGradient(-25,-25,rad*2)
        inner.setColorAt(0,QColor('#14668A'))
        inner.setColorAt(.7,QColor('#06283E'))
        inner.setColorAt(1,QColor('#031321'))
        painter.setPen(QPen(active,3)); painter.setBrush(inner)
        painter.drawEllipse(-rad,-rad,2*rad,2*rad)
        painter.setPen(white)
        painter.setFont(QFont('Arial',23,QFont.Bold))
        painter.drawText(-110,-32,220,48,Qt.AlignCenter,'J.A.R.V.I.S')
        painter.setPen(active)
        painter.setFont(QFont('Consolas',13,QFont.Bold))
        painter.drawText(-105,18,210,47,Qt.AlignCenter,self.etat)
        painter.restore()
        text(606, 732, 'ARC REACTOR  //  VOICE CORE', 10, cyan, True)
        text(581, 759, 'Statut commande : ' + self.etat, 10, dim)
        # Barres dynamiques selon l'état transmis par le moteur vocal.
        # C'est une animation d'état, pas une mesure du niveau du microphone.
        intensite = {'ATTENTE': .18, 'ECOUTE': .8, 'ACTIVATION': 1.,
                     'REFLEXION': .58, 'REPONSE': .92}.get(self.etat, .25)
        painter.save()
        painter.setPen(QPen(active, 3, Qt.SolidLine, Qt.RoundCap))
        for i in range(23):
            x = 641 + i * 8
            oscillation = abs(math.sin(self.phase * (1.3 if self.etat == 'ECOUTE' else .7) + i * .61))
            h = 3 + intensite * (6 + 13 * oscillation)
            painter.drawLine(int(x), int(792 - h/2), int(x), int(792 + h/2))
        painter.restore()

        # Right side panels below button region.
        text(1192, 134, 'GAMING CENTER', 13, cyan, True)
        panel(1176, 594, 281, 260, 'RX 9070 / CAPTEURS GPU')
        m=self.gpu_mesures
        def metric(k, suffix):
            v=m.get(k)
            return '--' if v is None else f'{v:.1f} {suffix}'
        text(1190, 655, 'CONNEXION : ' + ('ACTIVE' if m else 'EN ATTENTE'), 10, QColor('#48F5B5') if m else dim)
        text(1190, 690, 'TEMP       ' + metric('temperature','C'), 11)
        text(1190, 723, 'HOTSPOT    ' + metric('hotspot','C'), 11)
        text(1190, 756, 'CHARGE     ' + metric('charge','%'), 11)
        text(1190, 789, 'PUISSANCE  ' + metric('puissance','W'), 11)
        v,total=m.get('vram'),m.get('vram_totale')
        text(1190, 824, 'VRAM       ' + (f'{v/1024:.1f}/{total/1024:.1f} Go' if v is not None and total else '--'), 10)

        # Bottom status fits between the other regions.
        painter.setPen(QPen(QColor('#15506B'),1))
        painter.drawLine(337, 803, 1149, 803)
        text(355, 830, 'JARVIS // ' + ('PRET' if self.etat=='ATTENTE' else self.etat), 10, cyan, True)
        painter.setPen(white)
        painter.setFont(QFont('Arial',11))
        painter.drawText(351, 843, 782, 61, Qt.AlignCenter|Qt.TextWordWrap, self.dernier_message)
        painter.restore()
        painter.end()

    def closeEvent(self, event):
        self.fermeture_en_cours = True
        if self.processus_business is not None and self.processus_business.state() != QProcess.NotRunning:
            self.processus_business.terminate()
            if not self.processus_business.waitForFinished(1500):
                self.processus_business.kill()
                self.processus_business.waitForFinished(1000)
        self.timer_gpu.stop()
        self.gpu_executor.shutdown(wait=False, cancel_futures=True)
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
