import sounddevice as sd
from faster_whisper import WhisperModel
import requests
import subprocess
import datetime
import numpy as np
import unicodedata

FREQUENCE = 16000

print("JARVIS : Chargement de la reconnaissance vocale...")
whisper = WhisperModel("base", device="cpu", compute_type="int8")

def parler(texte):
    commande = """
Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voix.Volume = 100
$voix.Speak([Console]::In.ReadToEnd())
"""
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", commande],
        input=texte,
        text=True,
        encoding="utf-8",
        check=True
    )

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

    return " ".join(s.text.strip() for s in segments).strip()

def normaliser(texte):
    texte = texte.lower()
    texte = unicodedata.normalize("NFD", texte)
    return "".join(
        c for c in texte
        if unicodedata.category(c) != "Mn"
    )

def repondre(question):
    q = normaliser(question)

    if "quelle heure" in q or "heure est" in q:
        return "Il est " + datetime.datetime.now().strftime("%H heures %M")

    try:
        reponse = requests.post(
            "http://localhost:11434/api/chat",
            json={
                "model": "qwen2.5:7b",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Tu es JARVIS, un assistant personnel. "
                            "Réponds en français, clairement et brièvement. "
                            "Ne prétends pas contrôler des appareils "
                            "auxquels tu n'es pas connecté."
                        )
                    },
                    {"role": "user", "content": question}
                ],
                "stream": False
            },
            timeout=120
        )
        reponse.raise_for_status()
        return reponse.json()["message"]["content"].strip()

    except Exception as erreur:
        print("ERREUR IA :", erreur)
        return "Monsieur, je ne parviens pas à joindre mon intelligence artificielle."

print("JARVIS : Mode mains libres activé.")
print("Dites Jarvis pour commencer. Ctrl+C pour quitter.")

try:
    while True:
        texte = ecouter(3)
        phrase = normaliser(texte)

        if "jarvis" not in phrase and "jarvise" not in phrase:
            continue

        print("JARVIS : Activation détectée.")
        parler("Oui Monsieur, je vous écoute.")

        question = ecouter(7)
        print("VOUS :", question)

        if not question:
            parler("Je n'ai pas entendu votre question.")
            continue

        if "au revoir" in normaliser(question):
            parler("Au revoir Monsieur.")
            break

        reponse = repondre(question)
        print("JARVIS :", reponse)
        parler(reponse)
        print("JARVIS : Je suis de nouveau en attente de mon nom.")

except KeyboardInterrupt:
    print("\nJARVIS : Arrêt demandé.")