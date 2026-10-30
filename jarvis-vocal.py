
import sounddevice as sd
from faster_whisper import WhisperModel
import requests
import subprocess
from datetime import datetime

print("JARVIS : Chargement de la reconnaissance vocale...")
whisper = WhisperModel("base", device="cpu", compute_type="int8")
print("JARVIS : Systeme pret.")

def parler(texte):
    commande = """
Add-Type -AssemblyName System.Speech
$voix = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voix.Rate = 0
$voix.Volume = 100
$texte = [Console]::In.ReadToEnd()
$voix.Speak($texte)
"""
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", commande],
        input=texte,
        text=True,
        encoding="utf-8",
        check=True
    )

while True:
    try:
        input("\nAppuyez sur Entree pour parler (Ctrl+C pour quitter)...")

        print("JARVIS : Je vous ecoute...")
        audio = sd.rec(
            int(6 * 16000),
            samplerate=16000,
            channels=1,
            dtype="float32"
        )
        sd.wait()

        print("JARVIS : Analyse de votre voix...")
        segments, info = whisper.transcribe(
            audio.flatten(),
            language="fr",
            vad_filter=True
        )

        question = " ".join(s.text.strip() for s in segments)

        if not question:
            print("JARVIS : Je n'ai rien entendu.")
            continue

        print("VOUS :", question)

        if "quelle heure" in question.lower() or "l'heure" in question.lower():
            texte = "Il est " + datetime.now().strftime("%H heures %M")
        else:
            response = requests.post(
                "http://localhost:11434/api/chat",
                json={
                    "model": "qwen2.5:7b",
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Tu es JARVIS, un assistant personnel. "
                                "Reponds en francais, clairement et brievement. "
                                "Ne montre pas ton raisonnement interne."
                            )
                        },
                        {"role": "user", "content": question}
                    ],
                    "stream": False,
                    "options": {"temperature": 0.3}
                },
                timeout=120
            )
            response.raise_for_status()
            texte = response.json()["message"]["content"].strip()

        print("JARVIS :", texte)
        parler(texte)

    except KeyboardInterrupt:
        print("\nJARVIS : Au revoir.")
        break

    except Exception as e:
        print("ERREUR :", e)
