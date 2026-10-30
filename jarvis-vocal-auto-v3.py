import sounddevice as sd
from faster_whisper import WhisperModel
import requests
import subprocess
import datetime
import unicodedata
import re
import time
import os

# ==========================================
# CONFIGURATION
# ==========================================

FREQUENCE = 16000
MODELE_IA = "qwen2.5:7b"

print("JARVIS : Chargement de la reconnaissance vocale...")

whisper = WhisperModel(
    "small",
    device="cpu",
    compute_type="int8"
)


# ==========================================
# FAIRE PARLER JARVIS
# ==========================================

def parler(texte):
    texte = str(texte)

    script = """
Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voix.Rate = 0
$texte = [Console]::In.ReadToEnd()
$voix.Speak($texte)
"""

    try:
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                script
            ],
            input=texte,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False
        )
    except Exception as erreur:
        print("ERREUR VOIX :", erreur)


# ==========================================
# ECOUTER LE MICROPHONE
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

        segments, informations = whisper.transcribe(
            audio.flatten(),
            language="fr",
            vad_filter=True
        )

        texte = " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()

        return texte

    except Exception as erreur:
        print("ERREUR MICRO :", erreur)
        return ""


# ==========================================
# NORMALISER LES PHRASES
# ==========================================

def normaliser(texte):
    texte = texte.lower()

    texte = unicodedata.normalize(
        "NFD",
        texte
    )

    texte = "".join(
        caractere
        for caractere in texte
        if unicodedata.category(caractere) != "Mn"
    )

    texte = texte.replace("'", " ")
    texte = texte.replace("’", " ")

    texte = re.sub(
        r"[^a-z0-9 ]",
        " ",
        texte
    )

    texte = re.sub(
        r"\s+",
        " ",
        texte
    )

    return texte.strip()


# ==========================================
# DETECTER LE NOM JARVIS
# ==========================================

NOMS_JARVIS = [
    "jarvis",
    "jarvise",
    "jarvisse",
    "jervis",
    "jervise",
    "jervisse",
    "j arvis",
    "j arvise",
    "j arvisse",
    "jean vice",
    "jarvice"
]


def detecter_jarvis(texte):
    texte = normaliser(texte)

    return any(
        nom in texte
        for nom in NOMS_JARVIS
    )


# ==========================================
# EXTRAIRE LA QUESTION
# ==========================================

def extraire_question(texte):
    texte_normalise = normaliser(texte)

    for nom in sorted(
        NOMS_JARVIS,
        key=len,
        reverse=True
    ):
        position = texte_normalise.find(nom)

        if position != -1:
            question = texte_normalise[
                position + len(nom):
            ].strip()

            return question

    return ""


# ==========================================
# OUVRIR BRAVE
# ==========================================

def ouvrir_brave():
    chemins = [
        os.path.join(
            os.environ.get("PROGRAMFILES", ""),
            "BraveSoftware",
            "Brave-Browser",
            "Application",
            "brave.exe"
        ),

        os.path.join(
            os.environ.get("PROGRAMFILES(X86)", ""),
            "BraveSoftware",
            "Brave-Browser",
            "Application",
            "brave.exe"
        ),

        os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "BraveSoftware",
            "Brave-Browser",
            "Application",
            "brave.exe"
        )
    ]

    for chemin in chemins:
        if os.path.isfile(chemin):
            subprocess.Popen([chemin])
            return "J'ouvre Brave, Monsieur."

    return "Je ne trouve pas Brave sur cet ordinateur, Monsieur."


# ==========================================
# REPONDRE AUX QUESTIONS
# ==========================================

def repondre(question):
    question_normale = normaliser(question)

    # Commande vocale Brave
    if question_normale in ["bravo", "brave", "brav"]:
        return ouvrir_brave()

       # Ouvrir Brave, meme si Whisper comprend mal
    mots_brave = [
        "ouvre brave",
        "ouvrir brave",
        "lance brave",
        "ouvre bravo",
        "ouvrir bravo",
        "ouvres braves",
        "pouvre brav",
        "ouvre brav"
    ]

    if any(mot in question_normale for mot in mots_brave):
        return ouvrir_brave()
    if (
        "quelle heure" in question_normale
        or "l heure est" in question_normale
        or "heure est il" in question_normale
    ):
        maintenant = datetime.datetime.now()

        return (
            f"Il est {maintenant.hour:02d} heures "
            f"{maintenant.minute:02d}, Monsieur."
        )

    # Donner la date
    if (
        "quelle date" in question_normale
        or "quel jour" in question_normale
        or "date sommes nous" in question_normale
    ):
        maintenant = datetime.datetime.now()

        return (
            "Nous sommes le "
            + maintenant.strftime("%d/%m/%Y")
            + ", Monsieur."
        )

    # Interroger Ollama
    try:
        donnees = {
            "model": MODELE_IA,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Tu es JARVIS, un assistant personnel "
                        "intelligent inspiré d'Iron Man. "
                        "Tu réponds toujours en français. "
                        "Tu t'adresses à ton utilisateur "
                        "en disant Monsieur. "
                        "Tes réponses sont naturelles, "
                        "précises et assez courtes."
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

        reponse = resultat.json()

        return reponse["message"]["content"].strip()

    except requests.exceptions.ConnectionError:
        return (
            "Monsieur, je ne parviens pas à joindre "
            "mon intelligence artificielle Ollama."
        )

    except Exception as erreur:
        print("ERREUR OLLAMA :", erreur)

        return (
            "Monsieur, une erreur est survenue "
            "pendant ma réflexion."
        )


# ==========================================
# DEMARRAGE DE JARVIS
# ==========================================

print("")
print("====================================")
print("          JARVIS VERSION 3")
print("====================================")
print("")
print("JARVIS : Mode mains libres activé.")
print("JARVIS : Commande Brave disponible.")
print("JARVIS : Microphone prêt.")
print("JARVIS : Dites mon nom pour commencer.")
print("JARVIS : Ctrl+C pour quitter.")
print("")


# ==========================================
# BOUCLE PRINCIPALE
# ==========================================

try:
    while True:

        # Attendre le nom JARVIS
        texte = ecouter(3)

        if texte:
            print("ENTENDU :", texte)

        if not detecter_jarvis(texte):
            continue

        print("JARVIS : Activation détectée.")

        # Vérifier si une question accompagne le nom
        question = extraire_question(texte)

        # Si aucune question, demander la suite
        if not question:
            parler("Oui Monsieur, je vous écoute.")

            print(
                "JARVIS : En attente de votre question..."
            )

            question = ecouter(7)

        print("VOUS :", question)

        # Aucune question comprise
        if not question:
            parler(
                "Je n'ai pas entendu votre question."
            )
            continue

        # Commande pour arrêter JARVIS
        if "au revoir" in normaliser(question):
            parler("Au revoir Monsieur.")
            break

        # Traiter la demande
        print("JARVIS : Réflexion en cours...")

        reponse = repondre(question)

        print("JARVIS :", reponse)

        # Réponse vocale
        parler(reponse)

        # Retour automatique en veille
        print("")
        print("JARVIS : En attente de mon nom.")
        print("")

        time.sleep(0.5)

except KeyboardInterrupt:
    print("")
    print("JARVIS : Arrêt demandé.")

except Exception as erreur:
    print("ERREUR JARVIS :", erreur)