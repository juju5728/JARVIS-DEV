"""JARVIS Concours V9 : collecte RSS facultative, sans participation.

Commande explicite : python jarvis_concours_v9.py --rechercher
Sans option : aucune connexion, aucune modification de fichier.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from jarvis_concours_v9_core import (
    MAX_RSS_BYTES, extraire_pistes_rss, fusionner_pistes,
)

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "jarvis-concours-data" / "v9-pistes.json"
FEEDS = (
    ("France", "jeu concours gagnez voiture voyage carte cadeau high tech"),
    ("Europe", "free giveaway Europe open to France residents"),
    ("International", "international giveaway free worldwide France eligible"),
)


def sources_rss() -> list[tuple[str, str]]:
    """Trois recherches d'articles RSS, pas une liste de concours vérifiés."""
    base = "https://news.google.com/rss/search?"
    return [(name, base + urlencode({"q": query, "hl": "fr", "gl": "FR", "ceid": "FR:fr"}))
            for name, query in FEEDS]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Aucun suivi de redirection, même vers une adresse privée.


def lire_flux_public(url: str) -> bytes:
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc != "news.google.com"
            or parts.port not in (None, 443)):
        raise ValueError("Source RSS non autorisée.")
    req = Request(url, headers={
        "User-Agent": "JARVIS-Concours-V9/1.0 (RSS public, lecture seule)",
        "Accept": "application/rss+xml, application/xml, text/xml",
    })
    with build_opener(NoRedirect()).open(req, timeout=12) as response:
        if "xml" not in response.headers.get("Content-Type", "").lower():
            raise ValueError("La source n'a pas renvoyé un flux XML.")
        payload = response.read(MAX_RSS_BYTES + 1)
    if len(payload) > MAX_RSS_BYTES:
        raise ValueError("Flux RSS trop volumineux.")
    return payload


def _refuser_chemin_symbolique(path: Path) -> Path:
    """Normalise un chemin et refuse '..' ainsi que les liens de tous ses ancêtres."""
    path = Path(path)
    if '..' in path.parts:
        raise ValueError("Les segments '..' sont refusés dans les chemins de pistes.")
    path = Path(os.path.abspath(os.fspath(path)))
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError("Chemin contenant un fichier ou dossier symbolique refusé.")
    return path


def lire_pistes(path: Path) -> list[dict]:
    # Ne jamais lire un fichier arbitraire redirigé par un parent symbolique.
    path = _refuser_chemin_symbolique(path)
    if not path.exists():
        return []
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, list) or not all(isinstance(x, dict) for x in obj):
        raise ValueError("Fichier existant invalide ; aucun écrasement.")
    return obj


def sauvegarder(path: Path, pistes: list[dict]) -> None:
    # Vérifier toute la chaîne avant mkdir pour ne pas créer dans une cible redirigée.
    path = _refuser_chemin_symbolique(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Recontrôler après création des dossiers afin de détecter un changement concurrent.
    path = _refuser_chemin_symbolique(path)
    fd, name = tempfile.mkstemp(prefix=".v9-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(pistes, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def rechercher() -> tuple[int, list[str]]:
    """Collecte 3 flux autorisés, fusionne sans écraser les pistes déjà revues."""
    errors = []
    found = []
    for name, url in sources_rss():
        try:
            found.extend(extraire_pistes_rss(lire_flux_public(url), name))
        except (OSError, ValueError, TimeoutError, ImportError, ET.ParseError) as exc:
            errors.append(f"{name} : {type(exc).__name__} (flux indisponible ou invalide)")
    if not found:
        return 0, errors
    old = lire_pistes(OUTPUT)
    merged = fusionner_pistes(old, found)
    sauvegarder(OUTPUT, merged)
    return len(merged) - len(old), errors


def main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS Concours V9 — pistes RSS non vérifiées")
    parser.add_argument("--rechercher", action="store_true", help="Effectuer 3 lectures RSS publiques")
    args = parser.parse_args()
    if not args.rechercher:
        parser.print_help()
        return
    count, errors = rechercher()
    print(f"{count} nouvelle(s) piste(s) NON VÉRIFIÉE(S). Aucune participation.")
    print(f"Fichier local : {OUTPUT}")
    for error in errors:
        print("Attention :", error)


if __name__ == "__main__":
    main()
