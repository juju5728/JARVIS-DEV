
import sounddevice as sd
import numpy as np
from faster_whisper import WhisperModel

print("JARVIS : Initialisation de la reconnaissance vocale...")

modele = WhisperModel("base", device="cpu", compute_type="int8")

print("JARVIS : Je suis prêt à vous écouter.")

frequence = 16000
duree = 6

input("Appuyez sur Entrée pour parler...")

print("JARVIS : Je vous écoute...")
audio = sd.rec(
    int(duree * frequence),
    samplerate=frequence,
    channels=1,
    dtype="float32"
)
sd.wait()

print("JARVIS : Analyse de votre voix...")

segments, info = modele.transcribe(
    audio.flatten(),
    language="fr",
    beam_size=5,
    vad_filter=True
)

texte = " ".join(segment.text.strip() for segment in segments)

print("Vous avez dit :", texte if texte else "(aucune parole détectée)")
