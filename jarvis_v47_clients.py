"""V47: création, consultation et édition locales de fiches clients fictifs.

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


def ajouter_client_fictif(db_path: Path, *, nom: str, telephone: str = "", adresse: str = "") -> int:
    """Ajoute un client fictif avec champs strictement bornés, sans modifier les fiches existantes."""
    champs = (nom, telephone, adresse)
    if any(not isinstance(v, str) for v in champs):
        raise ValueError("Les champs du client doivent être du texte.")
    nom, telephone, adresse = (v.strip() for v in champs)
    if not (2 <= len(nom) <= 120) or len(telephone) > 30 or len(adresse) > 250:
        raise ValueError("Nom requis (2 à 120 caractères), téléphone (30 max), adresse (250 max).")
    if any(ord(ch) < 32 for v in (nom, telephone, adresse) for ch in v):
        raise ValueError("Caractères de contrôle interdits.")
    with sqlite_connection(db_path, readonly=False) as con:
        cursor = con.execute(
            "INSERT INTO clients (nom, telephone, adresse) VALUES (?, ?, ?)",
            (nom, telephone, adresse)
        )
        return cursor.lastrowid


def modifier_client_fictif(db_path: Path, client_id: int, *, nom: str, telephone: str = "", adresse: str = "", attendu: dict | None = None) -> None:
    """Modifie uniquement les coordonnées du client, jamais son identifiant ou ses brouillons."""
    if type(client_id) is not int or client_id <= 0:
        raise ValueError("Identifiant client invalide.")
    champs = (nom, telephone, adresse)
    if any(not isinstance(v, str) for v in champs):
        raise ValueError("Les champs du client doivent être du texte.")
    nom, telephone, adresse = (v.strip() for v in champs)
    if not (2 <= len(nom) <= 120) or len(telephone) > 30 or len(adresse) > 250:
        raise ValueError("Nom requis (2 à 120 caractères), téléphone (30 max), adresse (250 max).")
    if any(ord(ch) < 32 and ch not in "\\n\\t" for v in (nom, telephone, adresse) for ch in v):
        raise ValueError("Caractères de contrôle interdits.")
    if attendu is not None:
        if (type(attendu) is not dict or set(attendu) != {"nom", "telephone", "adresse"}
                or any(type(v) is not str for v in attendu.values())):
            raise ValueError("Version précédente de la fiche invalide.")
        where = ("id=? AND nom=? AND COALESCE(telephone,'')=? "
                 "AND COALESCE(adresse,'')=?")
        params = (client_id, attendu["nom"], attendu["telephone"], attendu["adresse"])
    else:
        where = "id=?"
        params = (client_id,)
    with sqlite_connection(db_path, readonly=False) as con:
        updated = con.execute(
            f"UPDATE clients SET nom=?, telephone=?, adresse=? WHERE {where}",
            (nom, telephone, adresse, *params)
        )
        if updated.rowcount != 1:
            raise ValueError("Client introuvable ou fiche modifiée depuis son chargement : recharge la fiche.")
