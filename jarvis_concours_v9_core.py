"""JARVIS Concours V9 — découverte RSS et vérification manuelle, sans participation.

Les flux et articles produisent uniquement des PISTES NON VÉRIFIÉES.
Aucun achat, inscription, envoi, CAPTCHA ou collecte de données personnelles.
"""
from __future__ import annotations

from datetime import date
import html
import ipaddress
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import xml.etree.ElementTree as ET

MAX_RSS_BYTES = 1_000_000
MAX_ITEMS = 60
TRACKING = {"fbclid", "gclid", "msclkid"}
NEGATIVE = (
    "casino", "poker", "loterie payante", "paris sportifs", "betting",
    "euromillions", "loto", "lotto results", "tirage du loto",
    "marathon", "football", "appel a candidatures", "job vacancy",
)
PRIZES = {
    "Voiture": ("voiture", "car giveaway", "win a car", "vehicule", "automobile"),
    "Voyage": ("voyage", "sejour", "travel giveaway", "win a trip", "holiday giveaway"),
    "Argent": ("argent a gagner", "cash prize", "cash giveaway", "euros a gagner"),
    "Carte cadeau": ("carte cadeau", "gift card", "bon d achat", "cheque cadeau"),
    "High-tech": ("smartphone", "iphone", "console", "playstation", "laptop", "ordinateur", "tablette"),
    "Petit lot": ("produits du quotidien", "accessoire", "coffret", "goodie", "cosmetique", "livre"),
}


def normaliser(value: str) -> str:
    text = unicodedata.normalize("NFD", str(value).lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", text)).strip()


def url_publique(value: str) -> str:
    """Normalise un lien candidat sans l'ouvrir. Refuse les adresses locales évidentes."""
    if not isinstance(value, str) or len(value) > 2048:
        return ""
    try:
        parts = urlsplit(value.strip())
        host = (parts.hostname or "").lower().rstrip(".")
        if parts.scheme != "https" or not host or parts.username or parts.password:
            return ""
        if parts.port not in (None, 443):
            return ""
        if host in {"localhost", "0.0.0.0"} or host.endswith((".localhost", ".local", ".internal", ".test")):
            return ""
        try:
            if not ipaddress.ip_address(host).is_global:
                return ""
        except ValueError:
            pass
        query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                 if not k.lower().startswith("utm_") and k.lower() not in TRACKING]
        return urlunsplit(("https", parts.netloc.lower(), parts.path or "/", urlencode(query), ""))
    except (ValueError, UnicodeError):
        return ""


def texte_brut(value: str, limit: int = 1000) -> str:
    without_tags = re.sub(r"<[^>]*>", " ", str(value or ""))
    return re.sub(r"\s+", " ", html.unescape(without_tags)).strip()[:limit]


def categoriser(titre: str, description: str) -> str | None:
    """Filtre prudent : un titre doit annoncer un concours et un lot à gagner."""
    t = normaliser(titre)
    if any(word in t for word in NEGATIVE):
        return None
    signal = ("jeu concours", "concours gratuit", "giveaway", "sweepstakes",
              "win a ", "win an ", "gagnez", "a gagner", "tirage au sort")
    if not any(word in t for word in signal):
        return None
    combined = t + " " + normaliser(description[:350])
    for category, words in PRIZES.items():
        if any(word in combined for word in words):
            return category
    if any(word in t for word in ("giveaway", "sweepstakes", "gagnez", "a gagner", "win a ", "win an ")):
        return "Autre lot"
    return None


def extraire_pistes_rss(payload: bytes, source: str) -> list[dict]:
    """Lit un RSS public fourni en entrée, sans requête réseau ni décision d'éligibilité."""
    if not isinstance(payload, bytes) or len(payload) > MAX_RSS_BYTES:
        raise ValueError("Flux RSS absent ou trop volumineux.")
    if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("DTD et entités XML interdites.")
    root = ET.fromstring(payload)
    result = []
    seen = set()
    for item in root.findall(".//item")[:MAX_ITEMS]:
        titre = texte_brut(item.findtext("title"), 250)
        url = url_publique(item.findtext("link") or "")
        description = texte_brut(item.findtext("description"))
        category = categoriser(titre, description)
        if not url or not titre or not category or url in seen:
            continue
        seen.add(url)
        result.append({
            "titre": titre, "url": url, "source": texte_brut(source, 100),
            "description": description, "date_publication": texte_brut(item.findtext("pubDate"), 100),
            "categorie": category, "statut": "À vérifier",
            "eligibilite_france": "Non vérifiée", "gratuit_verifie": False,
            "reglement_verifie": False,
        })
    return result


def statut_verification(
    *, france_autorisee: bool | None, gratuit: bool | None,
    achat_obligatoire: bool | None, frais: bool | None,
    reglement_url: str, date_limite: str, preuve: str,
    verification_humaine: bool, aujourd_hui: date | None = None,
) -> tuple[str, str]:
    """Seule une déclaration humaine complète peut valider une piste.

    Le texte RSS ou les indices extraits d'une page ne suffisent jamais.
    """
    now = aujourd_hui or date.today()
    if date_limite:
        if not isinstance(date_limite, str):
            return "À vérifier", "Date limite invalide : contrôle humain nécessaire."
        try:
            deadline = date.fromisoformat(date_limite)
        except (TypeError, ValueError):
            return "À vérifier", "Date limite invalide : contrôle humain nécessaire."
        if deadline < now:
            return "Exclu", "Date limite dépassée."
    else:
        deadline = None
    if france_autorisee is False:
        return "Exclu", "Résidents français exclus."
    if gratuit is False or achat_obligatoire is True or frais is True:
        return "Exclu", "Participation payante, achat ou frais requis."
    if not (france_autorisee is True and gratuit is True and
            achat_obligatoire is False and frais is False):
        return "À vérifier", "Éligibilité ou gratuité non démontrée."
    if not (verification_humaine is True and deadline and
            url_publique(reglement_url) and isinstance(preuve, str) and
            len(preuve.strip()) >= 12):
        return "À vérifier", "Règlement officiel, échéance et preuve humaine requis."
    return "Confirmé manuellement", "Conditions déclarées vérifiées par une personne ; recontrôler avant participation."


def fusionner_pistes(existantes: list[dict], nouvelles: list[dict]) -> list[dict]:
    """Conserve intégralement les fiches existantes, même avec une ancienne URL invalide.

    Les contrôles d'URL ne filtrent que les nouvelles pistes ; une fiche annotée
    manuellement ne doit jamais disparaître lors d'une collecte.
    """
    if not isinstance(existantes, list) or any(not isinstance(x, dict) for x in existantes):
        raise ValueError("Fiches existantes invalides : fusion refusée sans écrasement.")
    if not isinstance(nouvelles, list):
        raise ValueError("Nouvelles pistes invalides.")
    result = [dict(item) for item in existantes]
    seen = {url for item in existantes if (url := url_publique(item.get("url", "")))}
    for item in nouvelles:
        if not isinstance(item, dict):
            continue
        url = url_publique(item.get("url", ""))
        if not url or url in seen:
            continue
        seen.add(url)
        result.append(dict(item))
    return result
