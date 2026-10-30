
import os
import re
import time
import datetime
import subprocess
import unicodedata
import sys
import json
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import requests
import sounddevice as sd
from faster_whisper import WhisperModel


# ==========================================
# JARVIS V20 - STABLE TONY STARK
# WINDOWS 11
# ==========================================

FREQUENCE = 16000
MODELE_IA = "qwen2.5:7b"
DELAI_CONVERSATION = 35  # secondes de silence avant retour au mot d'activation
HISTORIQUE_MAX = 12  # messages utilisateur / assistant (6 echanges)
historique_ia = []
derniere_reponse_parlee = ""  # Protection contre une retranscription de la voix de JARVIS

print("JARVIS : Chargement de Whisper...")

whisper = WhisperModel(
    "small",
    device="cpu",
    compute_type="int8"
)


# ==========================================
# VOIX DE JARVIS
# ==========================================

def nettoyer_pour_voix(texte):
    """Retire le balisage Markdown pour la synthese, sans changer le journal."""
    t = str(texte)
    # Liens : dire le libelle, pas l'URL.
    t = re.sub(r'\[([^\]]+)\]\(https?://[^)]+\)', r'\1', t)
    t = re.sub(r'(?m)^\s{0,3}#{1,6}\s+', '', t)
    t = re.sub(r'(?m)^\s*[-*+]\s+', '', t)
    t = re.sub(r'(?m)^\s*(\d+)\.\s+', r'Etape \1 : ', t)
    t = re.sub(r'\*{1,3}|_{1,3}|`+', '', t)
    t = re.sub(r'(?m)^\s*>\s?', '', t)
    t = re.sub(r'\n{2,}', '. ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t


def parler(texte):
    """Transmet la phrase en UTF-8 via Base64 pour préserver les accents Windows."""
    import base64

    texte_b64 = base64.b64encode(nettoyer_pour_voix(texte).encode("utf-8")).decode("ascii")
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$voix.Rate = 0; "
        f"$texte = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{texte_b64}')); "
        "$voix.Speak($texte)"
    )
    try:
        resultat = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            errors="replace",
            check=False
        )
        if resultat.returncode != 0:
            print("ERREUR VOIX :", resultat.stderr.strip() or resultat.returncode)
    except Exception as erreur:
        print("ERREUR VOIX :", erreur)



# ==========================================
# MICROPHONE
# ==========================================

def ecouter(duree=3):
    """Écoute adaptative : commence à la voix et finit après une pause.
    duree définit la durée maximum approximative, sans garder le micro ouvert
    indéfiniment. Un bruit fort peut affecter le découpage.
    """
    import numpy as np
    from collections import deque

    taille = int(FREQUENCE * 0.10)
    tampon = deque(maxlen=4)  # 0,4 seconde avant le début reconnu
    blocs = []
    parle = False
    silence = 0
    attente = 0
    # Le gain du casque peut varier : seuil ajuste en douceur au bruit de fond.
    seuil = 0.012
    bruits = deque(maxlen=20)
    voix_consecutive = 0
    duree_max = max(8.0, min(14.0, float(duree)))
    try:
        with sd.InputStream(samplerate=FREQUENCE, channels=1,
                            dtype='float32', blocksize=taille) as flux:
            for _ in range(int(duree_max / 0.10)):
                audio, _overflow = flux.read(taille)
                fragment = audio[:, 0].copy()
                niveau = float(np.sqrt(np.mean(fragment ** 2)))
                if not parle:
                    tampon.append(fragment)
                    attente += 1
                    # Apprentissage prudent uniquement des blocs faibles, non de la voix.
                    if niveau < 0.025:
                        bruits.append(niveau)
                        if len(bruits) >= 5:
                            niveau_fond = sorted(bruits)[len(bruits) // 2]
                            seuil = max(0.009, min(0.035, niveau_fond * 2.8))
                    voix_consecutive = voix_consecutive + 1 if niveau >= seuil else 0
                    # Deux blocs de voix évitent l'activation par un claquement bref.
                    if voix_consecutive >= 2:
                        parle = True
                        blocs.extend(tampon)
                        silence = 0
                else:
                    blocs.append(fragment)
                    if niveau < seuil:
                        silence += 1
                    else:
                        silence = 0
                    if silence >= 12:  # 1,2 seconde de silence
                        break
        if not blocs:
            return ''
        signal = np.concatenate(blocs)
        segments, _ = whisper.transcribe(signal, language='fr', vad_filter=True)
        return ' '.join(segment.text.strip() for segment in segments).strip()
    except Exception as erreur:
        print('ERREUR MICRO :', erreur, flush=True)
        return ''


# ==========================================
# NORMALISATION
# ==========================================

def normaliser(texte):
    texte = str(texte).lower()
    texte = unicodedata.normalize("NFD", texte)

    texte = "".join(
        c for c in texte
        if unicodedata.category(c) != "Mn"
    )

    texte = texte.replace("'", " ").replace("’", " ")
    texte = re.sub(r"[^a-z0-9 ]", " ", texte)
    texte = re.sub(r"\s+", " ", texte)

    return texte.strip()


# ==========================================
# DETECTION DU NOM JARVIS
# ==========================================

NOMS_JARVIS = [
    "jarvis",
    "jarvise",
    "jarvisse",
    "jarvice",
    "jervis",
    "jervise",
    "jervisse",
    "j arvis",
    "j arvise",
    "j arvisse"
]


def trouver_nom_jarvis(texte):
    texte = normaliser(texte)

    for nom in sorted(NOMS_JARVIS, key=len, reverse=True):
        correspondance = re.search(
            r"\b" + re.escape(nom) + r"\b",
            texte
        )

        if correspondance:
            return correspondance

    return None


def detecter_jarvis(texte):
    return trouver_nom_jarvis(texte) is not None


def extraire_question(texte):
    texte = normaliser(texte)
    correspondance = trouver_nom_jarvis(texte)

    if correspondance:
        return texte[correspondance.end():].strip()

    return ""


# ==========================================
# CHEMINS DES APPLICATIONS
# ==========================================

def chemins_application(nom):
    pf = os.environ.get("PROGRAMFILES", "")
    pf86 = os.environ.get("PROGRAMFILES(X86)", "")
    local = os.environ.get("LOCALAPPDATA", "")

    if nom == "steam":
        return [
            os.path.join(pf86, "Steam", "steam.exe"),
            os.path.join(pf, "Steam", "steam.exe"),
            r"C:\Steam\steam.exe"
        ]

    if nom == "discord":
        return [
            os.path.join(local, "Discord", "Update.exe")
        ]

    if nom == "epic":
        return [
            os.path.join(
                pf86, "Epic Games", "Launcher",
                "Portal", "Binaries", "Win64",
                "EpicGamesLauncher.exe"
            ),
            os.path.join(
                pf, "Epic Games", "Launcher",
                "Portal", "Binaries", "Win64",
                "EpicGamesLauncher.exe"
            )
        ]

    if nom == "battlenet":
        return [
            os.path.join(
                pf86, "Battle.net",
                "Battle.net Launcher.exe"
            ),
            os.path.join(
                pf86, "Battle.net",
                "Battle.net.exe"
            ),
            os.path.join(
                pf, "Battle.net",
                "Battle.net Launcher.exe"
            ),
            os.path.join(
                pf, "Battle.net",
                "Battle.net.exe"
            )
        ]

    if nom == "brave":
        return [
            os.path.join(
                pf, "BraveSoftware",
                "Brave-Browser",
                "Application", "brave.exe"
            ),
            os.path.join(
                pf86, "BraveSoftware",
                "Brave-Browser",
                "Application", "brave.exe"
            ),
            os.path.join(
                local, "BraveSoftware",
                "Brave-Browser",
                "Application", "brave.exe"
            )
        ]

    return []


# ==========================================
# OUVERTURE DES APPLICATIONS
# ==========================================

def ouvrir_application(nom):
    chemins = chemins_application(nom)

    for chemin in chemins:
        if os.path.isfile(chemin):
            try:
                if nom == "discord":
                    subprocess.Popen([
                        chemin,
                        "--processStart",
                        "Discord.exe"
                    ])
                else:
                    subprocess.Popen([chemin])

                noms = {
                    "steam": "Steam",
                    "discord": "Discord",
                    "epic": "Epic Games",
                    "battlenet": "Battle.net",
                    "brave": "Brave"
                }

                return (
                    "J'ouvre "
                    + noms.get(nom, nom)
                    + ", Monsieur."
                )

            except Exception as erreur:
                print("ERREUR APPLICATION :", erreur)
                return (
                    "Impossible d'ouvrir cette "
                    "application, Monsieur."
                )

    return (
        "Je ne trouve pas cette application "
        "sur votre ordinateur, Monsieur."
    )


# ==========================================
# LANCER WARZONE VIA BATTLE.NET
# ==========================================

def lancer_warzone():
    try:
        os.startfile("battlenet://WZ")

        return (
            "Je tente de lancer Warzone "
            "avec Battle.net, Monsieur."
        )

    except Exception as erreur:
        print("ERREUR WARZONE :", erreur)

        ouvrir_application("battlenet")

        return (
            "Le lancement direct de Warzone "
            "n'est pas disponible. "
            "J'ouvre Battle.net, Monsieur."
        )


# ==========================================
# LANCER FORTNITE VIA EPIC GAMES
# ==========================================

def lancer_fortnite():
    try:
        os.startfile(
            "com.epicgames.launcher://apps/"
            "Fortnite?action=launch&silent=true"
        )

        return (
            "Je tente de lancer Fortnite "
            "avec Epic Games, Monsieur."
        )

    except Exception as erreur:
        print("ERREUR FORTNITE :", erreur)

        resultat = ouvrir_application("epic")

        return (
            "Le lancement direct de Fortnite "
            "n'est pas disponible. "
            + resultat
        )


# ==========================================
# COMMANDES VOCALES
# ==========================================

def commande_application(question):
    q = normaliser(question)

    # Fortnite
    if (
        "fortnite" in q
        or "fort night" in q
        or "fort nite" in q
    ):
        if any(
            mot in q
            for mot in [
                "ouvre", "ouvrir",
                "lance", "demarre"
            ]
        ) or q in [
            "fortnite", "fort night", "fort nite"
        ]:
            return lancer_fortnite()

    # Warzone
    if "warzone" in q or "war zone" in q:
        if any(
            mot in q
            for mot in [
                "ouvre", "ouvrir",
                "lance", "demarre"
            ]
        ) or q in ["warzone", "war zone"]:
            return lancer_warzone()

    # Battle.net
    if (
        "battle net" in q
        or "battlenet" in q
        or "battle point net" in q
    ):
        return ouvrir_application("battlenet")

    # Epic Games
    if (
        "epic games" in q
        or "epic game" in q
        or "epic" in q
        or "epique games" in q
    ):
        return ouvrir_application("epic")

    # Discord
    if ("discord" in q or "discor" in q) and any(m in q.split() for m in ["ouvre", "ouvrir", "lance", "demarre"]):
        return ouvrir_application("discord")

    # Steam
    if re.search(r"\b(steam|stime|stim)\b", q):
        return ouvrir_application("steam")

    # Brave
    variantes_brave = [
        "ouvre brave",
        "ouvrir brave",
        "lance brave",
        "ouvre bravo",
        "ouvres braves",
        "pouvre brav",
        "ouvre brav",
        "bravo",
        "brave",
        "brav"
    ]

    if any(v in q for v in variantes_brave):
        return ouvrir_application("brave")

    return None


# ==========================================
# INTELLIGENCE ARTIFICIELLE
# ==========================================

def commande_brave(question):
    texte = normaliser(question).strip()

    variantes = [
        "brave", "braves", "bravo", "grave", "brav"
    ]

    mots_ouverture = [
        "ouvre", "ouvres", "ouvrir", "lance", "demarre"
    ]

    mots = texte.split()

    return (
        any(mot in mots for mot in variantes)
        and any(mot in mots for mot in mots_ouverture)
    )


def etat_du_pc():
    """Diagnostic Windows local, sans accès Internet."""
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0.4)
        memoire = psutil.virtual_memory()
        # Utiliser le disque systeme (normalement C:\ sous Windows).
        disque = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + os.sep)
        return (
            f"Monsieur, voici l'état de votre ordinateur. "
            f"Le processeur est utilisé à {cpu:.0f} pour cent. "
            f"La mémoire vive est utilisée à {memoire.percent:.0f} pour cent, "
            f"soit {memoire.used / (1024 ** 3):.1f} giga-octets "
            f"sur {memoire.total / (1024 ** 3):.1f}. "
            f"Le disque système est rempli à {disque.percent:.0f} pour cent."
        )
    except ImportError:
        return "Monsieur, le module psutil manque dans l'environnement du moteur vocal."
    except Exception as erreur:
        print("ERREUR DIAGNOSTIC PC :", erreur)
        return "Monsieur, je n'arrive pas à lire les informations du PC."


def demande_etat_pc(q):
    # Expressions précises pour ne pas intercepter des questions générales.
    expressions = (
        "etat de mon pc", "etat du pc", "etat de l ordinateur",
        "etat de mon ordinateur", "diagnostic de mon pc", "diagnostic du pc",
        "diagnostic de l ordinateur", "performances de mon pc",
        "performances du pc", "utilisation du processeur",
        "utilisation de la ram", "utilisation de la memoire",
        "comment va mon pc", "comment se porte mon pc",
    )
    return any(expression in q for expression in expressions)



# ==========================================
# CONTROLE WINDOWS - COMMANDES LOCALES
# ==========================================

def controle_windows(question):
    """Actions locales explicites. Aucune commande libre de l'IA n'est executee."""
    import webbrowser
    from pathlib import Path
    q = normaliser(question)
    mots = set(q.split())
    verbes = {"ouvre", "ouvrir", "affiche", "lance", "demarre", "montre"}

    if ("youtube" in mots or "you tube" in q) and mots.intersection(verbes):
        webbrowser.open("https://www.youtube.com")
        return "J'ouvre YouTube, Monsieur."

    if ("gestionnaire des taches" in q or "gestionnaire de taches" in q) and mots.intersection(verbes):
        try:
            subprocess.Popen(["taskmgr.exe"])
            return "J'ouvre le Gestionnaire des tâches, Monsieur."
        except OSError:
            return "Je n'arrive pas à ouvrir le Gestionnaire des tâches, Monsieur."

    dossiers = {
        "telechargements": "Downloads", "telechargement": "Downloads",
        "documents": "Documents", "images": "Pictures", "bureau": "Desktop",
    }
    if "dossier" in mots and mots.intersection(verbes):
        for nom, sous_dossier in dossiers.items():
            if nom in mots:
                chemin = Path.home() / sous_dossier
                if not chemin.is_dir():
                    return f"Je ne trouve pas le dossier {nom}, Monsieur."
                os.startfile(str(chemin))
                return f"J'ouvre votre dossier {nom}, Monsieur."

    if "volume" in mots or "son" in mots:
        action = bool(mots.intersection({"regle", "mets", "mettre", "fixe", "augmente", "baisse", "diminue", "monte", "coupe", "retablis"}))
        if not action:
            return None
        pourcentage = re.search(r"\b(100|[1-9]?\d)\s*(?:pour cent|%)?\b", q)
        valeur = int(pourcentage.group(1)) if pourcentage else None
        if valeur is not None and ("volume" in mots or "son" in mots):
            try:
                from pycaw.pycaw import AudioUtilities
                from pycaw.api.endpointvolume import IAudioEndpointVolume
                from comtypes import CLSCTX_ALL
                haut_parleurs = AudioUtilities.GetSpeakers()
                try:
                    controle = haut_parleurs.EndpointVolume
                except AttributeError:
                    controle = haut_parleurs.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                controle.SetMasterVolumeLevelScalar(valeur / 100, None)
                return f"Volume réglé à {valeur} pour cent, Monsieur."
            except ImportError:
                return "Pour régler le volume précisément, installez pycaw dans l'environnement vocal, Monsieur."
            except Exception as erreur:
                print("ERREUR VOLUME :", erreur, flush=True)
                return "Je n'arrive pas à régler le volume, Monsieur."
        # Touches multimédias Windows (monte/baisse par petits paliers).
        if any(m in mots for m in ("augmente", "monte", "baisse", "diminue")):
            try:
                import ctypes
                touche = 0xAF if ("augmente" in mots or "monte" in mots) else 0xAE
                for _ in range(3):
                    ctypes.windll.user32.keybd_event(touche, 0, 0, 0)
                    ctypes.windll.user32.keybd_event(touche, 0, 2, 0)
                return "J'ai ajusté le volume, Monsieur."
            except Exception:
                return "Je n'arrive pas à modifier le volume, Monsieur."
    return None

def lire_capteurs_gpu_vocal():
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


def question_explication_gpu(question):
    """Questions de connaissance : ne jamais les transformer en lecture de capteurs."""
    q = normaliser(question)
    sujet = any(x in q for x in (
        "carte graphique", "gpu", "radeon", "rx 9070", "rx9070",
        "carte video", "processeur graphique"))
    explication = any(x in q for x in (
        "comment fonctionne", "comment marche", "a quoi sert",
        "explique", "expliquer", "principe", "role de", "c est quoi",
        "qu est ce qu", "difference entre", "pourquoi", "comment est fabriquee"))
    # Si l'utilisateur demande explicitement une mesure, ne pas bloquer les capteurs.
    mesure_directe = any(x in q for x in (
        "temperature actuelle", "temperature en ce moment", "combien de degres",
        "a combien de degres", "chauffe trop", "surchauffe", "etat actuel",
        "utilisation actuelle", "charge actuelle", "consommation actuelle"))
    return sujet and explication and not mesure_directe


def demande_gpu(question):
    """Réserve l'accès aux capteurs aux demandes explicites de mesures du GPU."""
    q = normaliser(question)
    if question_explication_gpu(question):
        return False
    references = (
        "carte graphique", "gpu", "radeon", "rx 9070", "rx9070",
        "rx 90 soif", "rx 90 septante", "rx 90 70", "rx neuf mille soixante dix",
        "r x 9070", "r x 90 soif", "rea deon", "read on",
        "carte video", "processeur graphique"
    )
    mesures = (
        "temperature", "degre", "chaud", "chauffe", "hotspot", "hot spot",
        "consommation", "puissance", "watt", "charge", "utilisation",
        "memoire video", "vram", "etat", "capteur", "surchauffe"
    )
    return any(ref in q for ref in references) and any(m in q for m in mesures)


def question_materiel_ambigu(question):
    """Demande une précision pour une référence technique incertaine seulement."""
    q = normaliser(question)
    if question_explication_gpu(question):
        return False
    variants = ("rx 90 soif", "rx 90", "rx9070", "rx 9070", "rea deon")
    return any(v in q for v in variants) and not demande_gpu(question)


def reponse_gpu(question):
    try:
        mesures = lire_capteurs_gpu_vocal()
    except Exception as erreur:
        print("CAPTEURS GPU :", str(erreur), flush=True)
        return ("Monsieur, les capteurs de la carte graphique sont indisponibles. "
                "Vérifiez que Libre Hardware Monitor est ouvert et que son serveur web "
                "fonctionne sur le port 8085.")

    q = normaliser(question)
    temperature = mesures.get("temperature")
    hotspot = mesures.get("hotspot")
    charge = mesures.get("charge")
    puissance = mesures.get("puissance")
    vram = mesures.get("vram")
    vram_total = mesures.get("vram_totale")
    segments = []
    def nombre(v):
        return str(round(v, 1)).replace(".", ",")

    if any(s in q for s in ("temperature", "degre", "chauffe", "chaud", "hotspot", "hot spot")):
        if temperature is not None:
            segments.append(f"la température est de {nombre(temperature)} degrés")
        if hotspot is not None:
            segments.append(f"le point le plus chaud est à {nombre(hotspot)} degrés")
    elif any(s in q for s in ("vram", "memoire video")):
        if vram is not None:
            segments.append(f"la mémoire vidéo utilisée est de {nombre(vram / 1024)} giga-octets")
        if vram_total is not None:
            segments.append(f"sur {nombre(vram_total / 1024)}")
    else:
        if temperature is not None:
            segments.append(f"la température est de {nombre(temperature)} degrés")
        if charge is not None:
            segments.append(f"la charge est de {nombre(charge)} pour cent")
        if puissance is not None:
            segments.append(f"la consommation est de {nombre(puissance)} watts")
    if not segments:
        return "Monsieur, les capteurs répondent mais la mesure demandée est indisponible."
    return "Monsieur, pour votre Radeon RX 9070, " + ", et ".join(segments) + "."


# ==========================================
# JARVIS V20 - ROUTINES ET COMMANDES MULTIPLES
# ==========================================

def commande_automatisation(question):
    """Exécute uniquement des actions locales connues, jamais du code donné par l'IA."""
    q = normaliser(question)
    routines_jeu = (
        "prepare mon pc pour jouer", "prepare l ordinateur pour jouer",
        "prepare mon ordinateur pour jouer", "mode gaming", "mode jeu",
    )
    if any(phrase in q for phrase in routines_jeu):
        # Pas de lancement de jeu imposé ni de modification du matériel.
        etapes = []
        etapes.append(ouvrir_application("steam"))
        volume = controle_windows("regle le volume a 35 pour cent")
        etapes.append(volume or "Le réglage du volume est indisponible.")
        etapes.append(etat_du_pc())
        return "Mode jeu : " + " ".join(etapes)

    # Ne pas exécuter une commande tronquée après un connecteur.
    if re.search(r"\b(puis|ensuite|et apres|et|deuxieme tache|secondement)\s*$", q):
        return "Monsieur, votre deuxième commande semble incomplète. Pouvez-vous la répéter entièrement ?"

    # Traduire les formulations de tâches numérotées vers « puis ».
    q = re.sub(r"\b(premiere tache|premierement)\b", "", q).strip()
    q = re.sub(r"\b(deuxieme tache|deuxiemement|secondement)\b", " puis ", q).strip()
    q = re.sub(r"\bet apres\b", " puis ", q)

    # Une suite formulée avec un séparateur mais sans verbe / objet complet.
    if re.search(r"\b(?:puis|ensuite)\s+(?:ouvre|ouvrir|lance|demarre|affiche)\s*$", q):
        return "Monsieur, votre dernière commande est incomplète. Que dois-je ouvrir ?"

    # Plusieurs commandes clairement séparées par « puis » / « ensuite ».
    # Au maximum trois actions autorisées : aucune exécution arbitraire.
    if not re.search(r"\b(?:puis|ensuite)\b", q):
        return None
    morceaux = [p.strip() for p in re.split(r"\b(?:puis|ensuite)\b", q) if p.strip()]
    if not (2 <= len(morceaux) <= 3):
        return "Monsieur, je peux exécuter deux ou trois commandes à la fois."
    # Validation intégrale AVANT d'agir : pas d'étape inconnue envoyée à l'IA.
    def action_autorisee(partie):
        mots = set(partie.split())
        verbes = {"ouvre", "ouvrir", "lance", "demarre", "affiche", "montre"}
        if demande_gpu(partie) or demande_etat_pc(partie):
            return True
        if mots.intersection(verbes) and (
            "youtube" in mots or "you tube" in partie or
            "gestionnaire des taches" in partie or
            "gestionnaire de taches" in partie or
            ("dossier" in mots and mots.intersection({"telechargement", "telechargements", "documents", "images", "bureau"})) or
            mots.intersection({"steam", "discord", "fortnite", "warzone", "brave", "epic", "battlenet"})
        ):
            return True
        if ("volume" in mots or "son" in mots) and mots.intersection(
            {"regle", "mets", "mettre", "fixe", "augmente", "baisse", "diminue", "monte"}
        ):
            return True
        return False

    if not all(action_autorisee(p) for p in morceaux):
        return "Monsieur, une des commandes n'est pas reconnue. Aucune action n'a été exécutée."
    resultats = []
    for partie in morceaux:
        if demande_gpu(partie):
            resultat = reponse_gpu(partie)
        elif demande_etat_pc(partie):
            resultat = etat_du_pc()
        else:
            resultat = controle_windows(partie)
            if resultat is None:
                resultat = commande_application(partie)
        resultats.append(resultat or "Une étape n'a pas pu être exécutée.")
    return " ".join(resultats)


def repondre_originale(question):
    q = normaliser(question)

    automatisation = commande_automatisation(question)
    if automatisation is not None:
        return automatisation

    if demande_gpu(question):
        return reponse_gpu(question)

    if question_materiel_ambigu(question):
        return ("Monsieur, souhaitez-vous connaître une mesure de votre RX 9070, "
                "ou obtenir une explication générale ?")

    action_windows = controle_windows(question)
    if action_windows is not None:
        return action_windows

    if demande_etat_pc(q):
        return etat_du_pc()

    # Heure et date reelles du PC Windows
    import datetime

    demandes_heure = [
        "quelle heure",
        "heure est il",
        "l heure est",
        "donne moi l heure",
        "dis moi l heure",
        "il est quelle heure",
        "heure actuelle"
    ]

    if any(expression in q for expression in demandes_heure):
        maintenant = datetime.datetime.now()
        return (
            f"Il est {maintenant.hour:02d} heures "
            f"{maintenant.minute:02d}, Monsieur."
        )

    demandes_date = [
        "quelle date",
        "quel jour",
        "date sommes nous",
        "nous sommes quel jour",
        "date aujourd hui"
    ]

    if any(expression in q for expression in demandes_date):
        maintenant = datetime.datetime.now()
        return (
            "Nous sommes le "
            + maintenant.strftime("%d/%m/%Y")
            + ", Monsieur."
        )

    resultat = commande_application(question)

    if resultat is not None:
        return resultat

    # Ollama
    try:
        donnees = {
            "model": MODELE_IA,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Tu es JARVIS, un assistant personnel "
                        "intelligent inspire d'Iron Man. "
                        "Tu reponds toujours en francais. "
                        "Tu t'adresses a l'utilisateur "
                        "en disant Monsieur. "
                        "Tes reponses sont naturelles, precises et courtes. "
                        "Tu peux utiliser le contexte recent de la conversation. "
                        "Ne pretends pas avoir execute une action sans preuve."
                    )
                },
                *historique_ia,
                {"role": "user", "content": question}
            ],
            "stream": False
        }

        resultat = requests.post(
            "http://localhost:11434/api/chat",
            json=donnees,
            timeout=120
        )

        resultat.raise_for_status()

        reponse = resultat.json()["message"]["content"].strip()
        if reponse:
            historique_ia.extend([
                {"role": "user", "content": question},
                {"role": "assistant", "content": reponse}
            ])
            del historique_ia[:-HISTORIQUE_MAX]
        return reponse or "Je n'ai pas de reponse pour le moment, Monsieur."

    except requests.exceptions.ConnectionError:
        return (
            "Monsieur, Ollama ne repond pas. "
            "Verifiez qu'il est demarre."
        )

    except Exception as erreur:
        print("ERREUR OLLAMA :", erreur)
        return "Une erreur est survenue, Monsieur."



# ============================================================
# V28 : CONTEXTE MATERIEL LOCAL, MEMOIRE COURTE NON PERSISTANTE
# ============================================================


# ============================================================
# V29 - INVENTAIRE MATERIEL REEL (WINDOWS, LECTURE SEULE)
# ============================================================
import subprocess
import time

_inventaire_cache = {"time": 0, "data": {}}

def _interroger_windows(classe, proprietes):
    """Retourne les éléments CIM en JSON; aucun changement de configuration."""
    noms = ','.join(proprietes)
    script = (f"Get-CimInstance -ClassName {classe} -ErrorAction Stop | "
              f"Select-Object {noms} | ConvertTo-Json -Compress -Depth 3")
    try:
        resultat = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=7, check=True
        )
        brut = resultat.stdout.decode('utf-8-sig', errors='replace').strip()
        if not brut:
            return []
        data = json.loads(brut)
        return data if isinstance(data, list) else [data]
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        return []

def inventaire_pc(force=False):
    maintenant = time.monotonic()
    if not force and _inventaire_cache['data'] and maintenant - _inventaire_cache['time'] < 300:
        return _inventaire_cache['data']
    import psutil
    gpu = _interroger_windows('Win32_VideoController', ['Name', 'AdapterRAM'])
    cpu = _interroger_windows('Win32_Processor', ['Name'])
    disques = _interroger_windows('Win32_DiskDrive', ['Model', 'Size'])
    try:
        ram = round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:
        ram = None
    data = {'gpu': gpu, 'cpu': cpu, 'disques': disques, 'ram': ram}
    _inventaire_cache.update(time=maintenant, data=data)
    return data

def question_identite_cpu(q):
    sujet = any(t in q for t in ('processeur', 'cpu'))
    intention = any(t in q for t in ('quel ', 'quelle ', 'modele', 'possede', 'mon pc', 'mon ordinateur', 'equipe'))
    return sujet and intention and not any(t in q for t in ('temperature', 'charge', 'utilisation', 'chauffe', 'fonctionne'))

def question_stockage(q):
    sujet = any(t in q for t in ('disque', 'ssd', 'stockage', 'disques durs'))
    return sujet and any(t in q for t in ('quel', 'quels', 'combien', 'capacite', 'possede', 'mon pc', 'mon ordinateur', 'installe'))

def reponse_inventaire_gpu():
    devices = inventaire_pc()['gpu']
    noms = [str(d.get('Name', '')).strip() for d in devices if d.get('Name')]
    if noms:
        return 'Monsieur, Windows détecte : ' + ', '.join(noms) + '.'
    return ('Monsieur, je ne parviens pas à identifier automatiquement la carte graphique '
            'avec Windows pour le moment. Les capteurs GPU peuvent toutefois rester accessibles.')

def reponse_inventaire_cpu():
    noms = [str(x.get('Name', '')).strip() for x in inventaire_pc()['cpu'] if x.get('Name')]
    return ('Monsieur, votre processeur détecté par Windows est ' + ', '.join(noms) + '.') if noms else 'Monsieur, impossible de lire le modèle du processeur pour le moment.'

def reponse_inventaire_disques():
    items = inventaire_pc()['disques']
    parts = []
    for d in items:
        nom = str(d.get('Model') or 'Disque inconnu').strip()
        try:
            go = int(d.get('Size')) / (1000 ** 3)
            parts.append(f'{nom}, {go:.0f} giga-octets')
        except (ValueError, TypeError):
            parts.append(nom)
    return ('Monsieur, Windows détecte les disques suivants : ' + '; '.join(parts) + '.') if parts else 'Monsieur, Windows ne m’a pas renvoyé la liste de vos disques.'

contexte_materiel = {"composant": None}

def est_question_identite_gpu(q):
    """Reconnaît l'identification de la carte, même si Whisper omet des mots.

    Ne confond pas questions explicatives, achats et mesures en temps réel.
    """
    q = normaliser(q)
    references = (
        "carte graphique", "cartes graphiques", "cartes graphique",
        "carte graphiques", "gpu", "carte video", "cartes video",
        "processeur graphique", "radeon", "rx 9070", "rx9070"
    )
    if not any(ref in q for ref in references):
        return False
    if any(m in q for m in (
        "temperature", "degre", "charge", "utilisation", "consommation",
        "chauffe", "hotspot", "puissance", "watt", "vram", "capteur",
        "remplacer", "acheter", "prix", "comparer", "meilleure",
        "comment fonctionne", "comment marche", "explique", "pourquoi"
    )):
        return False
    # "carte graphique possède mon ordinateur" est une transcription valide
    # même sans "quelle" ; les pluriels sont aussi possibles.
    identite = (
        "quel", "quelle", "quels", "quelles", "possede", "possedent",
        "equipe", "ai je", "j ai", "mon ordinateur", "mon pc", "ma machine",
        "c est quoi", "dis moi", "donne moi", "nom", "modele", "reference",
        "identifie", "install", "dans mon pc", "sur mon pc"
    )
    return any(terme in q for terme in identite)


def est_question_memoire_ram(q):
    ram = ("ram", "memoire vive")
    demande = ("combien", "quantite", "capacite", "taille", "quelle memoire")
    return any(r in q for r in ram) and any(m in q for m in demande)

def demande_mesure_sans_sujet(q):
    mesure = (
        "temperature", "degre", "chaud", "chauffe",
        "utilisation", "charge", "consommation", "puissance", "hotspot"
    )
    pronom = (
        "sa ", "son ", "ses ", "elle ", "il ", "en est",
        "et sa ", "et son ", "quelle est sa", "combien de degres"
    )
    direct = ("carte graphique", "gpu", "radeon", "processeur", "cpu", "ram", "memoire vive")
    return (
        any(m in q for m in mesure)
        and any(p in " " + q + " " for p in pronom)
        and not any(d in q for d in direct)
    )

# Intentions locales strictes, avant toute demande a Ollama.
def demande_ouverture_business(question):
    q = normaliser(question)
    # On ne transforme jamais une question commerciale en action.
    if re.search(r"\b(comment|pourquoi|conseil|creer|monter|developper|qu est ce|est ce que)\b", q):
        return False
    # Raccourci demande : dire simplement "Business" ouvre le module.
    if q in {"business", "bizness", "jarvis business", "module business", "assistant business"}:
        return True
    return bool(re.fullmatch(
        r"(?:(?:s il te plait|stp) )?"
        r"(?:ouvre|ouvres|ouvrir|lance|lances|lancer|demarre|demarres|demarrer|affiche|affiches|active|actives) "
        r"(?:(?:moi|le|la|mon|notre) )*"
        r"(?:(?:logiciel|application|module|assistant) )?"
        r"(?:(?:jarvis) )?(?:business|bizness)"
        r"(?: s il te plait| stp)?", q))

def repondre(question):
    q = normaliser(question)
    if demande_ouverture_business(q):
        # L'interface principale ouvre effectivement V32 en lisant VOUS :.
        return "J'ouvre JARVIS Business, Julien."
    if (any(m in q for m in ("jarvis trading", "assistant trading", "module trading"))
            and any(v in q for v in ("ouvre", "ouvrir", "lance", "lancer", "demarre", "active"))):
        return "Le module JARVIS Trading n'est pas encore installe. Nous le developperons plus tard, sur compte demo."

    # Identifier le matériel local sans solliciter Ollama ni inventer de capteur.
    if est_question_identite_gpu(q):
        contexte_materiel["composant"] = "gpu"
        return reponse_inventaire_gpu()

    if question_identite_cpu(q):
        contexte_materiel["composant"] = "cpu"
        return reponse_inventaire_cpu()

    if question_stockage(q):
        contexte_materiel["composant"] = "disque"
        return reponse_inventaire_disques()

    if est_question_memoire_ram(q):
        contexte_materiel["composant"] = "ram"
        try:
            import psutil
            total = psutil.virtual_memory().total / (1024 ** 3)
            return f"Votre ordinateur dispose de {total:.1f} giga-octets de mémoire vive, Monsieur."
        except Exception:
            return "Je ne peux pas lire la quantité de mémoire vive pour le moment, Monsieur."

    # Les mesures explicitement demandées ont priorité sur le contexte précédent.
    if demande_gpu(question):
        contexte_materiel["composant"] = "gpu"
        return reponse_gpu(question)

    # Une mesure sans nom de composant s'applique au dernier sujet pertinent.
    if demande_mesure_sans_sujet(q):
        if contexte_materiel["composant"] == "gpu":
            return reponse_gpu("carte graphique " + question)
        if contexte_materiel["composant"] == "cpu":
            return etat_du_pc()
        if contexte_materiel["composant"] == "ram":
            if any(m in q for m in ("utilisation", "charge")):
                return etat_du_pc()
            return "La mémoire vive ne possède pas de température accessible dans cette version de JARVIS, Monsieur."
        return ("Monsieur, parlez-vous de votre carte graphique, "
                "de la mémoire vive ou du processeur ?")

    # Une discussion explicite sur la carte graphique reste le contexte actif.
    if any(r in q for r in ("carte graphique", "radeon", "rx 9070", "gpu")):
        contexte_materiel["composant"] = "gpu"
    elif any(r in q for r in ("memoire vive", "ram")):
        contexte_materiel["composant"] = "ram"
    elif any(r in q for r in ("processeur", "cpu")):
        contexte_materiel["composant"] = "cpu"

    return repondre_originale(question)

# ==========================================
# DEMARRAGE
# ==========================================

print("")
print("====================================")
print("       JARVIS V22 ECOUTE FIABILISEE")
print("====================================")
print("")
print("JARVIS : Mode mains libres active.")
print("JARVIS : Steam disponible.")
print("JARVIS : Discord disponible.")
print("JARVIS : Epic Games disponible.")
print("JARVIS : Battle.net disponible.")
print("JARVIS : Warzone configure.")
print("JARVIS : Fortnite configure.")
print("JARVIS : Brave disponible.")
print("JARVIS : Dites mon nom pour commencer.")
print("JARVIS : Ctrl+C pour quitter.")
print("")


# ==========================================
# BOUCLE PRINCIPALE : MODE CONVERSATION V16
# ==========================================

# Le mode reste actif pendant 35 secondes de silence apres une reponse.
# "termine la conversation" revient au mode veille.
# "au revoir" quitte JARVIS comme dans les anciennes versions.

try:
    conversation_active = False
    derniere_activite = 0.0
    while True:
        texte = ecouter(10 if not conversation_active else 14)
        if texte:
            print("ENTENDU :", texte, flush=True)

        if not conversation_active:
            if not detecter_jarvis(texte):
                continue
            conversation_active = True
            print("JARVIS : Activation detectee.", flush=True)
            question = extraire_question(texte)
            if not question:
                parler("Oui Monsieur, je vous ecoute.")
                print("JARVIS : En attente de votre question...", flush=True)
                question = ecouter(14)
            derniere_activite = time.monotonic()
        else:
            if not texte.strip():
                if time.monotonic() - derniere_activite >= DELAI_CONVERSATION:
                    conversation_active = False
                    print("JARVIS : En attente de mon nom.", flush=True)
                continue
            question = extraire_question(texte) if detecter_jarvis(texte) else texte
            derniere_activite = time.monotonic()

        print("VOUS :", question, flush=True)
        question_normalisee = normaliser(question)
        if not question_normalisee:
            print("JARVIS : Je n'ai pas entendu votre question.", flush=True)
            continue
        # Evite de répondre à une longue phrase de sa propre synthèse vocale.
        # Ne bloque pas les commandes courtes légitimes de l'utilisateur.
        if (derniere_reponse_parlee and len(question_normalisee.split()) >= 6
                and (question_normalisee in normaliser(derniere_reponse_parlee)
                     or normaliser(derniere_reponse_parlee) in question_normalisee)):
            print("JARVIS : Echo de ma voix ignoré.", flush=True)
            continue

        if "au revoir" in question_normalisee:
            parler("Au revoir Monsieur.")
            break
        if any(x in question_normalisee for x in (
            "termine la conversation", "fin de conversation", "mode veille",
            "retourne en veille", "stop conversation"
        )):
            conversation_active = False
            parler("Bien Monsieur, je retourne en veille.")
            print("JARVIS : En attente de mon nom.", flush=True)
            continue
        if any(x in question_normalisee for x in (
            "oublie notre conversation", "efface la conversation", "reinitialise la conversation"
        )):
            historique_ia.clear()
            contexte_materiel['composant'] = None
            parler("Historique de conversation efface, Monsieur.")
            print("JARVIS : Historique de conversation efface.", flush=True)
            continue

        print("JARVIS : Reflexion en cours...", flush=True)
        reponse = repondre(question)
        print("JARVIS :", reponse, flush=True)
        derniere_reponse_parlee = reponse
        parler(reponse)
        derniere_activite = time.monotonic()
        print("JARVIS : Conversation active. Je vous ecoute...", flush=True)
        # En cas de question consecutive, pas besoin de redire JARVIS.

except KeyboardInterrupt:
    print("JARVIS : Arret demande.", flush=True)
except Exception as erreur:
    print("ERREUR JARVIS :", erreur, flush=True)
