import sounddevice as sd
from faster_whisper import WhisperModel
import numpy as np

print("JARVIS : Chargement de la reconnaissance vocale...")
modele = WhisperModel("base", device="cpu", compute_type="int8")

print("JARVIS : Activation vocale prête.")
print("Dites JARVIS pour me réveiller.")

while True:
    audio = sd.rec(
        int(3 * 16000),
        samplerate=16000,
        channels=1,
        dtype="float32"
    )
    sd.wait()

    segments, info = modele.transcribe(
        audio.flatten(),
        language="fr",
        vad_filter=True
    )

    texte = " ".join(s.text.strip() for s in segments).lower()

    if texte:
        print("Entendu :", texte)

    if "jarvis" in texte or "j'arvis" in texte:
        print("JARVIS : Oui Monsieur, je vous écoute.")
        break