
import sounddevice as sd
from faster_whisper import WhisperModel
import requests
import subprocess
import datetime
import unicodedata
import re
import time

# ======================================
# CONFIGURATION
# ======================================

FREQUENCE = 16000
MODELE_IA = "qwen2.5:7b"

print("JARVIS : Chargement de la reconnaissance vocale...")

whisper = WhisperModel(
    "small",
    device="cpu",
    compute_type="int8"
)

# ======================================
# VOIX DE JARVIS
# ======================================

def parler(texte):
    commande = """
Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voix.Volume = 100
$texte = [Console]::In.ReadToEnd()
$voix.Speak($texte)
"""
    try:
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                commande
            ],
            input=texte,
            text=True,
            encoding="utf-8",
            check=True,
            timeout=120
        )

    except Exception as erreur:
        print("ERREUR VOIX :", erreur)


# ======================================
# MICROPHONE ET RECONNAISSANCE
# ======================================

def ecouter(duree=3):
    audio = sd.rec(
        int(duree * FREQUENCE),
        samplerate=FREQUENCE,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    segments, info = whisper.transcribe(
        audio.flatten(),
        language="fr",
        vad_filter=True
    )

    return " ".join(
        segment.text.strip()
        for segment in segments
    ).strip()


# ======================================
# NORMALISATION DES MOTS
# ======================================

def normaliser(texte):
    texte = texte.lower()

    texte = unicodedata.normalize(
        "NFD",
        texte
    )

    return "".join(
        caractere
        for caractere in texte
        if unicodedata.category(caractere) != "Mn"
    )


# ======================================
# DETECTION DU NOM JARVIS
# ======================================

VARIANTES_JARVIS = [
    "jarvis",
    "jarvise",
    "jarvisse",
    "jervis",
    "jervise",
    "jervisse",
    "jean vice",
    "jean-vice",
    "djarvis",
    "j'arvis",
    "j'arvisse",
    "j'arvise"
]


def detecter_jarvis(texte):
    phrase = normaliser(texte)
    phrase = re.sub(r"[^a-z0-9]+", "", phrase)

    for variante in VARIANTES_JARVIS:
        nom = normaliser(variante)
        nom = re.sub(r"[^a-z0-9]+", "", nom)

        if nom in phrase:
            return True

    return False


# ======================================
# EXTRACTION DE LA QUESTION
# ======================================

def extraire_question(texte):
    phrase = normaliser(texte)

    for variante in sorted(
        VARIANTES_JARVIS,
        key=len,
        reverse=True
    ):
        nom = normaliser(variante)

        position = phrase.find(nom)

        if position != -1:
            question = texte[
                position + len(nom):
            ]

            return question.strip(" ,.!?")

    return ""


# ======================================
# INTELLIGENCE ARTIFICIELLE
# ======================================

def repondre(question):
    q = normaliser(question)

    # Heure locale du PC
    if "quelle heure" in q or "heure est" in q:
        return (
            "Il est " +
            datetime.datetime.now().strftime(
                "%H heures %M"
            )
        )

    # Date locale du PC
    if "quelle date" in q or "quel jour" in q:
        return (
            "Nous sommes le " +
            datetime.datetime.now().strftime(
                "%d/%m/%Y"
            )
        )

    # Intelligence artificielle locale
    try:
        reponse = requests.post(
            "http://localhost:11434/api/chat",
            json={
                "model": MODELE_IA,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Tu es JARVIS, un assistant "
                            "personnel intelligent. "
                            "Tu réponds toujours en français. "
                            "Tu t'adresses à ton utilisateur "
                            "avec politesse. "
                            "Tes réponses sont claires, "
                            "naturelles et relativement courtes. "
                            "Ne prétends jamais contrôler "
                            "des appareils non connectés."
                        )
                    },
                    {
                        "role": "user",
                        "content": question
                    }
                ],
                "stream": False
            },
            timeout=120
        )

        reponse.raise_for_status()

        return reponse.json()[
            "message"
        ]["content"].strip()

    except Exception as erreur:
        print("ERREUR IA :", erreur)

        return (
            "Monsieur, je ne parviens pas "
            "à joindre mon intelligence artificielle."
        )


# ======================================
# DEMARRAGE DE JARVIS
# ======================================

print("")
print("================================")
print("       JARVIS VERSION 2")
print("================================")
print("")
print("JARVIS : Mode mains libres activé.")
print("JARVIS : Microphone prêt.")
print("JARVIS : Dites mon nom pour commencer.")
print("JARVIS : Ctrl+C pour quitter.")
print("")


# ======================================
# BOUCLE PRINCIPALE
# ======================================

try:
    while True:

        # Attente du nom JARVIS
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

        # Traitement de la question
        print("JARVIS : Réflexion en cours...")

        reponse = repondre(question)

        print("JARVIS :", reponse)

        # Réponse dans les haut-parleurs
        parler(reponse)

        # Retour automatique en veille
        print("")
        print(
            "JARVIS : En attente de mon nom."
        )
        print("")

        time.sleep(0.5)

except KeyboardInterrupt:
    print("")
    print("JARVIS : Arrêt demandé.")

except Exception as erreur:
    print("ERREUR JARVIS :", erreur)
