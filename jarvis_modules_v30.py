# JARVIS V30 - Routeur de modules independants
import subprocess
import sys
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
MODULES = {"business": "jarvis-business-v0.py"}

def lancer_module(nom):
    nom = str(nom).lower().strip()
    fichier = MODULES.get(nom)
    if not fichier:
        return "Ce module n'est pas encore disponible, Monsieur."
    chemin = DOSSIER / fichier
    if not chemin.is_file():
        return "Le fichier du module " + nom + " est introuvable dans le dossier JARVIS."
    # Lance dans un processus distinct : le moteur vocal reste operationnel.
    subprocess.Popen([sys.executable, str(chemin)], cwd=str(DOSSIER),
                     creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    return "JARVIS Business est ouvert, Monsieur."
