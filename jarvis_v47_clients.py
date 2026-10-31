"""V47: consultation locale des fiches clients fictifs (lecture seule).

Pas de migration de base, pas d'accès Internet, pas de données réelles.
Les brouillons sont filtrés par client et ne quittent pas le PC.
"""
import re
from pathlib import Path

from jarvis_v45_core import read_json, sqlite_connection

DRAFT_ID = re.compile(r"brouillon-[0-9]{8}-[0-9]{6}-[a-f0-9]{8}\.json\Z")


def fiche_client(db_path: Path, drafts_dir: Path, client_id: int) -> dict:
    """Fiche du client existant, historique des brouillons V46 (maximum 50)."""
    if type(client_id) is not int or client_id <= 0:
        raise ValueError("Identifiant client invalide.")
    with sqlite_connection(db_path) as con:
        row = con.execute(
            "SELECT id, nom, COALESCE(telephone,''), COALESCE(adresse,'') "
            "FROM clients WHERE id=?", (client_id,)
        ).fetchone()
    if row is None:
        raise ValueError("Client introuvable.")
    history = []
    if drafts_dir.is_dir():
        for path in drafts_dir.iterdir():
            if not path.is_file() or not DRAFT_ID.fullmatch(path.name):
                continue
            try:
                data = read_json(path)
                if type(data) is not dict or data.get("client_id") != client_id:
                    continue
                history.append({
                    "reference": path.stem,
                    "date": str(data.get("cree_le", ""))[:19],
                    "document": str(data.get("document", ""))[:100],
                    "etat": str(data.get("etat", ""))[:50],
                })
            except (OSError, ValueError, TypeError, KeyError):
                # Brouillon corrompu: ne jamais modifier ni détruire le fichier.
                continue
    history.sort(key=lambda item: item["reference"], reverse=True)
    return {
        "id": row[0], "nom": row[1], "telephone": row[2], "adresse": row[3],
        "historique": history[:50],
    }
