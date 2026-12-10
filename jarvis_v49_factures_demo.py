"""V49 : registre SQLite isolé de factures fictives NON ÉMISES.


Aucune intégration HTTP, aucun envoi, aucun document fiscal officiel.

Les devis V48 et les bases V45–V48 ne sont jamais modifiés.

"""

from datetime import datetime, timezone

from contextlib import closing

import json

import os

from pathlib import Path

import re

import sqlite3

import time


from jarvis_v48_pdf import prepare


SCHEMA = """

CREATE TABLE IF NOT EXISTS numeros_demo (

    annee INTEGER PRIMARY KEY,

    dernier INTEGER NOT NULL CHECK(dernier BETWEEN 0 AND 999999)

);

CREATE TABLE IF NOT EXISTS factures_demo (

    numero TEXT PRIMARY KEY,

    source_devis TEXT NOT NULL UNIQUE,

    cree_le TEXT NOT NULL,

    contenu TEXT NOT NULL,

    total_ttc_centimes INTEGER NOT NULL CHECK(total_ttc_centimes >= 0)

);

CREATE TABLE IF NOT EXISTS paiements_demo (

    id INTEGER PRIMARY KEY AUTOINCREMENT,

    numero TEXT NOT NULL REFERENCES factures_demo(numero),

    cree_le TEXT NOT NULL,

    montant_centimes INTEGER NOT NULL CHECK(montant_centimes > 0),

    commentaire TEXT NOT NULL

);

CREATE INDEX IF NOT EXISTS paiements_demo_numero ON paiements_demo(numero);

"""

NUMERO = re.compile(r"DEMO-FAC-(20\d{2})-(\d{6})\Z")

APPLICATION_ID = 1247163449  # Signature ASCII "JV49"

DATABASE_VERSION = 49



def _instant(instant):

    if instant is None:

        instant = datetime.now(timezone.utc)

    if not isinstance(instant, datetime) or instant.tzinfo is None or instant.utcoffset() is None:

        raise ValueError('Date UTC avec fuseau requise.')

    return instant.astimezone(timezone.utc)



def _chemin_sans_lien_symbolique(chemin, message):

    """Normalise un chemin local et refuse les segments '..' et tous ses liens."""

    chemin = Path(chemin)

    if '..' in chemin.parts:

        raise ValueError(message + " Les segments '..' sont refusés.")

    chemin = Path(os.path.abspath(os.fspath(chemin)))

    for parent in (chemin, *chemin.parents):

        if parent.is_symlink():

            raise ValueError(message)

    return chemin



def _connecter(chemin, *, creation=False):

    chemin = _chemin_sans_lien_symbolique(

        chemin,

        'Les chemins contenant un fichier ou dossier symbolique sont refusés pour le registre V49.',

    )

    if chemin.name != 'factures-demo-v49.sqlite3' or not chemin.parent.is_dir():

        raise ValueError('Chemin de base de démonstration .sqlite3 dans un dossier existant requis.')


    # Création exclusive : SQLite ne doit jamais ouvrir un fichier préexistant

    # comme s'il s'agissait d'un nouveau registre V49.

    created = False

    if creation:

        flags = os.O_CREAT | os.O_EXCL | os.O_RDWR

        if hasattr(os, 'O_BINARY'):

            flags |= os.O_BINARY

        try:

            fd = os.open(str(chemin), flags, 0o600)

        except FileExistsError:

            if chemin.is_symlink() or not chemin.is_file():

                raise ValueError('Registre V49 préexistant non régulier ou symbolique refusé.')

        else:

            os.close(fd)

            created = True

    elif not chemin.is_file():

        raise ValueError('Registre de factures fictives introuvable.')


    connexion = None

    try:

        connexion = sqlite3.connect(str(chemin), timeout=15)

        connexion.execute('PRAGMA foreign_keys=ON')

        connexion.execute('PRAGMA busy_timeout=15000')


        if created:

            # Marqueur SQLite propre à V49, posé uniquement sur le fichier

            # que ce processus vient de créer avec O_EXCL.

            connexion.execute('BEGIN IMMEDIATE')

            connexion.execute(f'PRAGMA application_id={APPLICATION_ID}')

            connexion.execute(f'PRAGMA user_version={DATABASE_VERSION}')

            connexion.commit()

        else:

            # Un autre thread peut avoir créé le fichier juste avant nous.

            # Attendre brièvement son marqueur, sans jamais initialiser un

            # fichier existant non reconnu.

            deadline = time.monotonic() + (3.0 if creation else 0.0)

            while True:

                try:

                    application_id = connexion.execute('PRAGMA application_id').fetchone()[0]

                    version = connexion.execute('PRAGMA user_version').fetchone()[0]

                except sqlite3.DatabaseError as exc:

                    raise ValueError('Fichier préexistant non reconnu comme registre SQLite V49.') from exc

                if application_id == APPLICATION_ID and version == DATABASE_VERSION:

                    break

                if (creation and application_id in (0, APPLICATION_ID)

                        and version in (0, DATABASE_VERSION) and time.monotonic() < deadline):

                    time.sleep(0.01)

                    continue

                raise ValueError('Registre existant refusé : marqueur V49 absent ou invalide. Aucun fichier préexistant n’est initialisé.')

        return connexion

    except BaseException:

        if connexion is not None:

            connexion.close()

        if created:

            # Ne retirer que le fichier nouvellement créé par cet appel.

            try:

                if chemin.is_file() and not chemin.is_symlink():

                    chemin.unlink()

            except OSError:

                pass

        raise



def _initialiser(connexion):

    connexion.executescript(SCHEMA)



def creer_depuis_devis(chemin, devis, entreprise, client, *, confirmation=False, instant=None):

    """Crée une copie fictive figée depuis un devis V48, jamais une facture émise."""

    if confirmation is not True:

        raise ValueError('Confirmation humaine explicite obligatoire.')

    if not isinstance(devis, dict) or not isinstance(devis.get('reference'), str):

        raise ValueError('Référence du devis fictif requise.')

    if not re.fullmatch(r'[A-Za-z0-9_-]{3,100}', devis['reference']):

        raise ValueError('Référence du devis non conforme.')

    if not devis['reference'].startswith('DEMO-'):

        raise ValueError('Référence de devis explicitement fictive requise.')

    if not isinstance(client, dict) or not isinstance(entreprise, dict):

        raise ValueError('Identités fictives du client et de l’entreprise requises.')

    client_name = client.get('nom')

    company_name = entreprise.get('raison_sociale')

    fictional_markers = ('fictif', 'fictive', 'démonstration', 'demonstration')

    if not isinstance(client_name, str) or not any(marker in client_name.casefold() for marker in fictional_markers):

        raise ValueError('Le client doit être explicitement identifié comme fictif.')

    if not isinstance(company_name, str) or not any(marker in company_name.casefold() for marker in fictional_markers):

        raise ValueError('L’entreprise doit être explicitement identifiée comme fictive.')

    # Recalcul et validation V48 ; ne pas croire les totaux stockés.

    snapshot = prepare(devis, entreprise, client)

    date = _instant(instant)

    if not 2000 <= date.year <= 2099:

        raise ValueError('Année de démonstration hors limites.')

    source = devis['reference']

    with closing(_connecter(chemin, creation=True)) as db, db:

        _initialiser(db)

        db.execute('BEGIN IMMEDIATE')

        if db.execute('SELECT 1 FROM factures_demo WHERE source_devis=?', (source,)).fetchone():

            raise ValueError('Une facture de démonstration existe déjà pour ce devis.')

        row = db.execute('SELECT dernier FROM numeros_demo WHERE annee=?', (date.year,)).fetchone()

        sequence = (row[0] if row else 0) + 1

        if sequence > 999999:

            raise ValueError('Numérotation de démonstration épuisée pour cette année.')

        numero = f'DEMO-FAC-{date.year}-{sequence:06d}'

        contenu = {

            'type': 'FACTURE_FICTIVE_NON_EMISE', 'etat': 'DEMONSTRATION_NON_EMISE',

            'numero': numero, 'source_devis': source,

            'cree_le_utc': date.isoformat(), 'snapshot_v48': snapshot,

            'calcul': snapshot['calcul'], 'mention': 'DÉMONSTRATION — NON ÉMISE — NE PAS ENVOYER',

        }

        db.execute('INSERT INTO factures_demo(numero,source_devis,cree_le,contenu,total_ttc_centimes) VALUES(?,?,?,?,?)',

                   (numero, source, contenu['cree_le_utc'], json.dumps(contenu, ensure_ascii=False, allow_nan=False), snapshot['calcul']['ttc']))

        db.execute('INSERT INTO numeros_demo(annee,dernier) VALUES(?,?) ON CONFLICT(annee) DO UPDATE SET dernier=excluded.dernier',

                   (date.year, sequence))

    return numero



def _numero(numero):

    if not isinstance(numero, str) or not NUMERO.fullmatch(numero):

        raise ValueError('Numéro de facture fictive invalide.')

    return numero



def fiche_facture(chemin, numero):

    numero = _numero(numero)

    with closing(_connecter(chemin)) as db, db:

        _initialiser(db)

        row = db.execute('SELECT contenu,total_ttc_centimes FROM factures_demo WHERE numero=?', (numero,)).fetchone()

        if row is None:

            raise ValueError('Facture fictive introuvable.')

        paiements = [dict(id=p[0], cree_le_utc=p[1], montant_centimes=p[2], commentaire=p[3])

                     for p in db.execute('SELECT id,cree_le,montant_centimes,commentaire FROM paiements_demo WHERE numero=? ORDER BY id', (numero,))]

    facture = json.loads(row[0]); total = row[1]; paye = sum(p['montant_centimes'] for p in paiements)

    facture['paiements_demo'] = paiements

    facture['solde_fictif_centimes'] = total - paye

    facture['statut_paiement_demo'] = 'PAYEE_FICTIVEMENT' if paye == total else ('PARTIEL_FICTIF' if paye else 'NON_PAYEE_FICTIVEMENT')

    return facture



def enregistrer_paiement_fictif(chemin, numero, montant_centimes, *, confirmation=False, commentaire='', instant=None):

    if confirmation is not True:

        raise ValueError('Confirmation humaine explicite obligatoire.')

    numero = _numero(numero)

    if type(montant_centimes) is not int or not 0 < montant_centimes <= 10**12:

        raise ValueError('Montant fictif en centimes strictement positif requis.')

    if not isinstance(commentaire, str) or len(commentaire) > 300 or any(ord(c) < 32 for c in commentaire):

        raise ValueError('Commentaire de démonstration invalide.')

    date = _instant(instant).isoformat()

    with closing(_connecter(chemin)) as db, db:

        _initialiser(db)

        db.execute('BEGIN IMMEDIATE')

        row = db.execute('SELECT total_ttc_centimes FROM factures_demo WHERE numero=?', (numero,)).fetchone()

        if row is None:

            raise ValueError('Facture fictive introuvable.')

        paye = db.execute('SELECT COALESCE(SUM(montant_centimes),0) FROM paiements_demo WHERE numero=?', (numero,)).fetchone()[0]

        if montant_centimes > row[0] - paye:

            raise ValueError('Paiement fictif supérieur au solde.')

        cur = db.execute('INSERT INTO paiements_demo(numero,cree_le,montant_centimes,commentaire) VALUES(?,?,?,?)',

                         (numero, date, montant_centimes, commentaire))

        return cur.lastrowid



def preparer_avoir_fictif(chemin, numero):

    """Simple aperçu non enregistré : aucune numérotation, aucun avoir émis."""

    fiche = fiche_facture(chemin, numero)

    return {'type': 'PROJET_AVOIR_FICTIF_NON_EMIS', 'source_facture': numero,

            'montant_initial_ttc_centimes': fiche['calcul']['ttc'],

            'paiements_fictifs_centimes': fiche['calcul']['ttc'] - fiche['solde_fictif_centimes'],

            'etat': 'A_ETUDIER_MANUELLEMENT', 'mention': 'AUCUN AVOIR ÉMIS'}



def historique_factures_fictives(chemin):

    """Liste les simulations sans modifier les instantanés ni les paiements."""

    with closing(_connecter(chemin)) as db:

        _initialiser(db)

        rows = db.execute("""

            SELECT f.numero, f.source_devis, f.cree_le, f.total_ttc_centimes,

                   COALESCE(SUM(p.montant_centimes), 0)

            FROM factures_demo AS f

            LEFT JOIN paiements_demo AS p ON p.numero = f.numero

            GROUP BY f.numero, f.source_devis, f.cree_le, f.total_ttc_centimes

            ORDER BY f.cree_le DESC, f.numero DESC

        """).fetchall()

    return [

        {

            'numero': numero, 'source_devis': source, 'cree_le_utc': date,

            'total_ttc_centimes': total, 'paye_fictivement_centimes': paye,

            'solde_fictif_centimes': total - paye,

            'statut_paiement_demo': (

                'PAYEE_FICTIVEMENT' if paye == total

                else 'PARTIEL_FICTIF' if paye else 'NON_PAYEE_FICTIVEMENT'

            ),

        }

        for numero, source, date, total, paye in rows

    ]

