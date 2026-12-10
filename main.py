# JARVIS — lanceur unique (Windows 11) — version propre v2, Business v49
# Vérifie ce qu'il faut, explique ce qui manque, puis lance l'interface v37.
# L'interface lance ensuite toute seule le moteur vocal v31.
# Le Business v49 se lance à part : .venv\Scripts\python.exe jarvis_v49_mobile.py
# (http://127.0.0.1:8773/), l'interface v37 lance encore le Business v32 desktop.
# Usage : .venv\Scripts\python.exe main.py
# Ne pas renommer les fichiers : l'interface attend
#   jarvis-vocal-auto-v31-voix.py et jarvis-business-v32.py dans ce dossier.

import os
import subprocess
import sys
import urllib.request
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
PYTHON_VENV = DOSSIER / ".venv" / "Scripts" / "python.exe"
INTERFACE = DOSSIER / "jarvis-interface-v37-voix.py"
MOTEUR_VOCAL = DOSSIER / "jarvis-vocal-auto-v31-voix.py"
BUSINESS_V49 = DOSSIER / "jarvis_v49_mobile.py"

OLLAMA_URL = "http://localhost:11434/api/tags"
LHM_URL = "http://127.0.0.1:8085/data.json"


def verifier_url(url, delai=2):
    """Retourne True si le serveur local répond, False sinon."""
    try:
        with urllib.request.urlopen(url, timeout=delai) as reponse:
            return 200 <= reponse.status < 300
    except Exception:
        return False


def main():
    print("JARVIS — vérification avant démarrage (version propre v2, Business v49)")
    print("Dossier :", DOSSIER)
    print()

    if os.name != "nt":
        print("ERREUR : ce projet marche uniquement sur Windows 11.")
        print("Lance-le sur ton PC Windows, pas ici.")
        return 1

    # 1. Python du .venv : obligatoire, sinon on ne peut rien lancer.
    if not PYTHON_VENV.is_file():
        print("ERREUR : Python du dossier .venv introuvable.")
        print("Attendu :", PYTHON_VENV)
        print("Crée-le d'abord dans ce dossier, puis installe les prérequis :")
        print("  python -m venv .venv")
        print(r"  .venv\Scripts\python.exe -m pip install -r requirements.txt")
        return 1
    print("OK : .venv trouvé.")

    # 2. Fichiers attendus.
    manquants = [f for f in (INTERFACE, MOTEUR_VOCAL) if not f.is_file()]
    if manquants:
        print("ERREUR : fichier(s) manquant(s) dans ce dossier :")
        for f in manquants:
            print("  -", f.name)
        return 1
    print("OK : interface v37 et moteur vocal v31 trouvés.")
    if BUSINESS_V49.is_file():
        print("OK : Business v49 trouvé (à lancer à part : jarvis_v49_mobile.py, port 8773).")
    else:
        print("ATTENTION : Business v49 introuvable (jarvis_v49_mobile.py).")

    # 3. Ollama : obligatoire pour les réponses, mais on lance quand même
    # l'interface pour que Julien voie l'erreur clairement dans le HUD.
    ollama_ok = verifier_url(OLLAMA_URL)
    if ollama_ok:
        print("OK : Ollama répond sur http://localhost:11434")
    else:
        print("ATTENTION : Ollama ne répond pas sur http://localhost:11434")
        print("  -> Démarre Ollama, puis vérifie que le modèle qwen2.5:7b est installé :")
        print("     ollama list")
        print("     ollama pull qwen2.5:7b")
        print("  Sans Ollama, Jarvis dira : « Ollama ne répond pas. »")

    # 4. LibreHardwareMonitor : optionnel, juste pour les capteurs GPU.
    lhm_ok = verifier_url(LHM_URL)
    if lhm_ok:
        print("OK : LibreHardwareMonitor répond sur http://127.0.0.1:8085")
    else:
        print("ATTENTION : LibreHardwareMonitor ne répond pas sur http://127.0.0.1:8085")
        print("  -> Lance LibreHardwareMonitor avec son serveur web activé (port 8085).")
        print("  Sans lui, Jarvis démarre quand même, mais sans les capteurs GPU.")

    print()
    print("Lancement de l'interface v37...")
    print("Pour quitter : ferme la fenêtre HUD.")
    print()
    try:
        resultat = subprocess.run(
            [str(PYTHON_VENV), "-u", str(INTERFACE)],
            cwd=str(DOSSIER),
        )
        return resultat.returncode
    except KeyboardInterrupt:
        print()
        print("Arrêt demandé. Au revoir, Monsieur.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
