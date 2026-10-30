
import os
import re
import time
import datetime
import subprocess
import unicodedata
import webbrowser

import requests
import sounddevice as sd
from faster_whisper import WhisperModel


# ==========================================
# JARVIS V4 - GAMING
# Windows 11 - Ollama - Whisper
# ==========================================

FREQUENCE = 16000
MODELE_IA = "qwen2.5:7b"

print("JARVIS : Chargement de Whisper...")

whisper = WhisperModel(
    "small",
    device="cpu",
    compute_type="int8"
)


# ==========================================
# VOIX DE JARVIS
# ==========================================

def parler(texte):
    script = """
Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voix.Rate = 0
$texte = [Console]::In.ReadToEnd()
$voix.Speak($texte)
"""

    try:
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", script],
            input=str(texte),
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False
        )
    except Exception as erreur:
        print("ERREUR VOIX :", erreur)


# ==========================================
# MICROPHONE
# ==========================================

def ecouter(duree=3):
    try:
        audio = sd.rec(
            int(duree * FREQUENCE),
            samplerate=FREQUENCE,
            channels=1,
            dtype="float32"
        )
        sd.wait()

        segments, infos = whisper.transcribe(
            audio.flatten(),
            language="fr",
            vad_filter=True
        )

        return " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()

    except Exception as erreur:
        print("ERREUR MICRO :", erreur)
        return ""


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
# DETECTION DE JARVIS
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
    "j arvisse",
    "jean vice"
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
# RECHERCHE DES APPLICATIONS
# ==========================================

def chemins_application(nom):
    pf = os.environ.get("PROGRAMFILES", "")
    pf86 = os.environ.get("PROGRAMFILES(X86)", "")
    local = os.environ.get("LOCALAPPDATA", "")
    appdata = os.environ.get("APPDATA", "")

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
                pf86, "Battle.net", "Battle.net Launcher.exe"
            ),
            os.path.join(
                pf86, "Battle.net", "Battle.net.exe"
            ),
            os.path.join(
                pf, "Battle.net", "Battle.net Launcher.exe"
            ),
            os.path.join(
                pf, "Battle.net", "Battle.net.exe"
            )
        ]

    if nom == "brave":
        return [
            os.path.join(
                pf, "BraveSoftware", "Brave-Browser",
                "Application", "brave.exe"
            ),
            os.path.join(
                pf86, "BraveSoftware", "Brave-Browser",
                "Application", "brave.exe"
            ),
            os.path.join(
                local, "BraveSoftware", "Brave-Browser",
                "Application", "brave.exe"
            )
        ]

    return []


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
                    "J'ouvre " + noms.get(nom, nom)
                    + ", Monsieur."
                )

            except Exception as erreur:
                print("ERREUR APPLICATION :", erreur)
                return "Impossible d'ouvrir cette application."

    return (
        "Je ne trouve pas cette application. "
        "Nous devrons vérifier son emplacement, Monsieur."
    )


# ==========================================
# WARZONE VIA BATTLE.NET
# ==========================================

def lancer_warzone():
    # Code de lancement Call of Duty / Warzone
    # via le protocole Battle.net.
    #
    # Selon la version de Battle.net et du jeu,
    # ce lien peut ouvrir le lanceur sans
    # demarrer directement Warzone.

    try:
        os.startfile("battlenet://WZ")
        return (
            "Je tente de lancer Warzone "
            "avec Battle.net, Monsieur."
        )
    except Exception as erreur:
        print("WARZONE :", erreur)

        resultat = ouvrir_application("battlenet")
        return (
            "Le lancement direct n'est pas disponible. "
            + resultat
        )


# ==========================================
# COMMANDES VOCALES
# ==========================================

def commande_application(question):
    q = normaliser(question)

    # Warzone en priorite
    if "warzone" in q or "war zone" in q:
        if any(
            mot in q
            for mot in ["ouvre", "ouvrir", "lance", "demarre"]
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
    if "discord" in q or "discor" in q:
        return ouvrir_application("discord")

    # Steam
    if re.search(r"\b(steam|stime|stim)\b", q):
        return ouvrir_application("steam")

    # Brave - variantes observees avec Whisper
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
# INTELLIGENCE DE JARVIS
# ==========================================

def repondre(question):
    q = normaliser(question)

    # Commandes locales avant Ollama
    resultat = commande_application(question)

    if resultat is not None:
        return resultat

    # Heure
    if (
        "quelle heure" in q
        or "heure est il" in q
        or "l heure est" in q
    ):
        maintenant = datetime.datetime.now()

        return (
            f"Il est {maintenant.hour:02d} heures "
            f"{maintenant.minute:02d}, Monsieur."
        )

    # Date
    if (
        "quelle date" in q
        or "quel jour" in q
        or "date sommes nous" in q
    ):
        return (
            "Nous sommes le "
            + datetime.datetime.now().strftime("%d/%m/%Y")
            + ", Monsieur."
        )

    # Intelligence locale Ollama
    try:
        donnees = {
            "model": MODELE_IA,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Tu es JARVIS, un assistant personnel "
                        "inspire d'Iron Man. "
                        "Reponds toujours en francais. "
                        "Adresse-toi a ton utilisateur "
                        "en disant Monsieur. "
                        "Sois naturel, precis et concis."
                    )
                },
                {
                    "role": "user",
                    "content": question
                }
            ],
            "stream": False
        }

        resultat = requests.post(
            "http://localhost:11434/api/chat",
            json=donnees,
            timeout=120
        )

        resultat.raise_for_status()

        return resultat.json()["message"]["content"].strip()

    except requests.exceptions.ConnectionError:
        return (
            "Monsieur, Ollama ne repond pas. "
            "Verifiez qu'il est demarre."
        )

    except Exception as erreur:
        print("ERREUR OLLAMA :", erreur)
        return "Une erreur est survenue, Monsieur."


# ==========================================
# DEMARRAGE
# ==========================================

print("")
print("====================================")
print("        JARVIS VERSION 4 GAMING")
print("====================================")
print("")
print("JARVIS : Mode mains libres active.")
print("JARVIS : Steam disponible.")
print("JARVIS : Discord disponible.")
print("JARVIS : Epic Games disponible.")
print("JARVIS : Battle.net disponible.")
print("JARVIS : Warzone configure.")
print("JARVIS : Brave disponible.")
print("JARVIS : Dites mon nom pour commencer.")
print("JARVIS : Ctrl+C pour quitter.")
print("")


# ==========================================
# BOUCLE PRINCIPALE
# ==========================================

try:
    while True:
        texte = ecouter(3)

        if texte:
            print("ENTENDU :", texte)

        if not detecter_jarvis(texte):
            continue

        print("JARVIS : Activation detectee.")

        question = extraire_question(texte)

        if not question:
            parler("Oui Monsieur, je vous ecoute.")
            print(
                "JARVIS : En attente de votre question..."
            )
            question = ecouter(7)

        print("VOUS :", question)

        if not question:
            parler("Je n'ai pas entendu votre question.")
            continue

        if "au revoir" in normaliser(question):
            parler("Au revoir Monsieur.")
            break

        print("JARVIS : Reflexion en cours...")

        reponse = repondre(question)

        print("JARVIS :", reponse)
        parler(reponse)

        print("")
        print("JARVIS : En attente de mon nom.")
        print("")

        time.sleep(0.5)

except KeyboardInterrupt:
    print("")
    print("JARVIS : Arret demande.")

except Exception as erreur:
    print("ERREUR JARVIS :", erreur)
