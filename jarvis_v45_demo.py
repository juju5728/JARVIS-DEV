"""Initialiser uniquement une nouvelle base fictive, sans écraser de fichier."""

import sqlite3

from jarvis_v45_core import DATA, DB, sqlite_connection



def main():

    DATA.mkdir(parents=True,exist_ok=True)

    # Création exclusive avant toute connexion SQLite.

    with DB.open('xb'):

        pass

    with sqlite_connection(DB, readonly=False) as db:

        db.executescript("""

        CREATE TABLE clients(id INTEGER PRIMARY KEY, nom TEXT NOT NULL, telephone TEXT, adresse TEXT);

        CREATE TABLE catalogue(id INTEGER PRIMARY KEY, designation TEXT NOT NULL, unite TEXT, prix_centimes INTEGER, actif INTEGER);

        INSERT INTO clients VALUES(1,'Client Fictif Démonstration','','Adresse fictive');

        INSERT INTO catalogue VALUES(1,'Remplacement mitigeur','unité',12345,1);

        INSERT INTO catalogue VALUES(2,'Main-d’œuvre plomberie','heure',4250,1);

        """)

    print('Base fictive créée. Aucun fichier existant remplacé.')


if __name__=='__main__':main()
