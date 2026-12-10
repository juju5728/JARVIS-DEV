"""Tests V47 indépendants, sur données entièrement fictives."""

import sqlite3

import tempfile

from contextlib import closing

import unittest

from pathlib import Path


from jarvis_v45_core import atomic_json

from jarvis_v47_clients import fiche_client, ajouter_client_fictif, modifier_client_fictif



class FichesClientsTests(unittest.TestCase):

    def setUp(self):

        self.tmp = tempfile.TemporaryDirectory()

        self.addCleanup(self.tmp.cleanup)

        root = Path(self.tmp.name)

        self.db = root / "clients.db"

        self.drafts = root / "brouillons-v46"

        self.drafts.mkdir()

        with closing(sqlite3.connect(self.db)) as con:

            with con:

                con.execute("CREATE TABLE clients (id INTEGER PRIMARY KEY, nom TEXT, telephone TEXT, adresse TEXT)")

                con.executemany("INSERT INTO clients VALUES(?,?,?,?)", [

                    (1, "Client fictif A", "0000000000", "Adresse fictive A"),

                    (2, "Client fictif B", "", "Adresse fictive B"),

                ])


    def draft(self, suffix, cid):

        atomic_json(self.drafts / f"brouillon-20261031-12000{suffix}-abcdef12.json", {

            "client_id": cid, "cree_le": "2026-10-31T12:00:00",

            "document": "Devis brouillon", "etat": "BROUILLON_NON_EMIS"

        })


    def test_add_synthetic_client_and_read_back(self):

        new_id=ajouter_client_fictif(self.db, nom="Client fictif C",

                                     telephone="0000000000", adresse="Adresse test")

        self.assertGreater(new_id, 2)

        result=fiche_client(self.db, self.drafts, new_id)

        self.assertEqual(result["nom"], "Client fictif C")

        self.assertEqual(result["historique"], [])

        self.assertEqual(fiche_client(self.db, self.drafts, 1)["nom"], "Client fictif A")


    def test_reject_invalid_new_client(self):

        for nom in ("", "A", "X"*121):

            with self.subTest(nom=nom[:8]), self.assertRaises(ValueError):

                ajouter_client_fictif(self.db, nom=nom)

        with self.assertRaises(ValueError):

            ajouter_client_fictif(self.db, nom="Client fictif", telephone="1"*31)


    def test_modify_client_keeps_history_and_identifier(self):

        self.draft("1", 1)

        modifier_client_fictif(self.db, 1, nom="Client fictif A modifié",

                              telephone="0123456789", adresse="Adresse modifiée")

        fiche=fiche_client(self.db, self.drafts, 1)

        self.assertEqual(fiche["nom"], "Client fictif A modifié")

        self.assertEqual(fiche["telephone"], "0123456789")

        self.assertEqual(fiche["adresse"], "Adresse modifiée")

        self.assertEqual(len(fiche["historique"]), 1)

        self.assertEqual(fiche_client(self.db, self.drafts, 2)["nom"], "Client fictif B")


    def test_modify_rejects_unknown_or_invalid_client(self):

        for cid in (0, "1", True, 999):

            with self.subTest(cid=cid), self.assertRaises(ValueError):

                modifier_client_fictif(self.db, cid, nom="Nom valide")

        for name in ("", "X", "Y"*121):

            with self.subTest(name=name[:5]), self.assertRaises(ValueError):

                modifier_client_fictif(self.db, 1, nom=name)

        self.assertEqual(fiche_client(self.db, self.drafts, 1)["nom"], "Client fictif A")


    def test_modify_detects_stale_version_and_preserves_current_data(self):

        self.draft("1", 1)

        expected = {"nom": "Client fictif A", "telephone": "0000000000",

                    "adresse": "Adresse fictive A"}

        modifier_client_fictif(self.db, 1, nom="Première modification",

                              attendu=expected)

        with self.assertRaisesRegex(ValueError, "recharge la fiche"):

            modifier_client_fictif(self.db, 1, nom="Écrasement interdit",

                                  attendu=expected)

        fiche = fiche_client(self.db, self.drafts, 1)

        self.assertEqual(fiche["nom"], "Première modification")

        self.assertEqual(len(fiche["historique"]), 1)


    def test_modify_rejects_invalid_previous_version(self):

        for attendu in ({}, {"nom": "A"}, {"nom": "A", "telephone": 1, "adresse": ""}, []):

            with self.subTest(attendu=attendu), self.assertRaises(ValueError):

                modifier_client_fictif(self.db, 1, nom="Nouveau nom", attendu=attendu)

        self.assertEqual(fiche_client(self.db, self.drafts, 1)["nom"], "Client fictif A")


    def test_fiche_and_client_isolation(self):

        self.draft("1", 1)

        self.draft("2", 2)

        fiche = fiche_client(self.db, self.drafts, 1)

        self.assertEqual(fiche["nom"], "Client fictif A")

        self.assertEqual(fiche["telephone"], "0000000000")

        self.assertEqual(len(fiche["historique"]), 1)

        self.assertTrue(fiche["historique"][0]["reference"].endswith("120001-abcdef12"))


    def test_unknown_and_invalid_id(self):

        for value in (0, -1, "1", True, 999):

            with self.subTest(value=value), self.assertRaises(ValueError):

                fiche_client(self.db, self.drafts, value)


    def test_ignores_unrelated_and_broken_files(self):

        (self.drafts / "other.json").write_text("{}", encoding="utf-8")

        (self.drafts / "brouillon-20261031-120003-abcdef12.json").write_text("{", encoding="utf-8")

        self.assertEqual(fiche_client(self.db, self.drafts, 1)["historique"], [])



if __name__ == "__main__":

    unittest.main()


