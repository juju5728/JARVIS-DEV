"""V45: configuration commune, calcul en centimes et stockage atomique local."""

import json

import os

import sqlite3

import tempfile

import threading

from contextlib import contextmanager

from decimal import Decimal, ROUND_HALF_UP, localcontext

from pathlib import Path


ROOT = Path(__file__).resolve().parent

# Aucun repli implicite sur les données historiques.

DATA = Path(os.environ.get('JARVIS_V45_DATA_DIR', str(ROOT / 'jarvis-business-demo-v45'))).expanduser()

if not DATA.is_absolute():

    raise ValueError('JARVIS_V45_DATA_DIR doit être un chemin absolu')

DATA = DATA.resolve()

DB = DATA / 'business.db'

_threads = {}

_guard = threading.Lock()



def line_amount(row):

    with localcontext() as ctx:

        ctx.prec = 80

        q = Decimal(str(row['quantite']).replace(',', '.'))

        p = row['prix_ht_centimes']

        if not q.is_finite() or not 0 < q <= 100000 or type(p) is not int or not 0 <= p <= 1000000000:

            raise ValueError('Ligne invalide')

        return int((q*p).quantize(Decimal('1'), rounding=ROUND_HALF_UP))



def calculate(lines, rate):

    vat = Decimal(str(rate).replace(',', '.'))

    if vat not in (Decimal('0'), Decimal('5.5'), Decimal('10'), Decimal('20')):

        raise ValueError('TVA invalide')

    amounts = [line_amount(row) for row in lines]

    ht = sum(amounts)

    tax = int((Decimal(ht)*vat/100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))

    return {'lignes': amounts, 'ht': ht, 'tva': tax, 'ttc': ht+tax}



@contextmanager

def lock(path):

    """Verrou threads + processus, fichier stable; système de fichiers local requis."""

    path = Path(path)

    path.parent.mkdir(parents=True, exist_ok=True)

    with _guard:

        mutex = _threads.setdefault(str(path.resolve()), threading.RLock())

    with mutex, path.open('a+b') as handle:

        if os.name == 'nt':

            import msvcrt

            # Windows permet de verrouiller un octet au-delà de EOF.

            # Ne pas écrire dans cet octet avant d'avoir acquis le verrou.

            handle.seek(0)

            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)

        else:

            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)

        try:

            yield

        finally:

            if os.name == 'nt':

                handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)

            else:

                fcntl.flock(handle, fcntl.LOCK_UN)



def atomic_json(path, value):

    path = Path(path)

    raw = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)

    with lock(path.with_suffix(path.suffix+'.lock')):

        fd, name = tempfile.mkstemp(prefix='.'+path.name, suffix='.tmp', dir=path.parent)

        try:

            with os.fdopen(fd, 'w', encoding='utf-8') as stream:

                stream.write(raw); stream.flush(); os.fsync(stream.fileno())

            os.replace(name, path)

            if os.name != 'nt':

                fd_dir = os.open(path.parent, os.O_RDONLY)

                try: os.fsync(fd_dir)

                finally: os.close(fd_dir)

        finally:

            Path(name).unlink(missing_ok=True)



def read_json(path):

    # Windows peut refuser open/replace pendant qu'un autre handle est ouvert.

    # Le même verrou protège ouverture, lecture, fermeture et remplacement.

    path = Path(path)

    with lock(path.with_suffix(path.suffix+'.lock')):

        return json.loads(path.read_text(encoding='utf-8'))



@contextmanager

def sqlite_connection(path, *, readonly=True):

    """Transaction ET fermeture déterministe, y compris sur exception."""

    path = Path(path).resolve()

    target = path.as_uri()+'?mode=ro' if readonly else str(path)

    connection = sqlite3.connect(target, uri=readonly)

    try:

        with connection:

            yield connection

    finally:

        connection.close()

