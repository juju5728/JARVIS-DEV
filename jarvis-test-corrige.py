
import sounddevice as sd
from faster_whisper import WhisperModel
import unicodedata
import re

FREQUENCE = 16000

print("JARVIS : Chargement de Whisper...")
whisper = WhisperModel("base", device="cpu", compute_type="int8")

def normaliser(texte):
    texte = texte.lower()
    texte = unicodedata.normalize("NFD", texte)
    texte = "".join(
        c for c in texte
        if unicodedata.category(c) != "Mn"
    )
    return texte

def detecter_jarvis(texte):
    texte = normaliser(texte)
    texte = re.sub(r"[^a-z0-9]+", "", texte)

    variantes = [
        "jarvis",
        "jarvise",
        "jarvisse",
        "jervis",
        "jervise",
        "jeanvice",
        "djarvis"
    ]

    return any(nom in texte for nom in variantes)

print("JARVIS : Test de detection active.")
print("Prononcez JARVIS. Ctrl+C pour quitter.")

try:
    while True:
        print("JARVIS : Microphone en ecoute...")

        audio = sd.rec(
            int(3 * FREQUENCE),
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

        texte = " ".join(
            s.text.strip() for s in segments
        ).strip()

        if texte:
            print("ENTENDU :", texte)

        if detecter_jarvis(texte):
            print("JARVIS : Activation detectee !")
            print("JARVIS : Oui Monsieur, je vous ecoute.")

except KeyboardInterrupt:
    print("\nJARVIS : Test termine.")
