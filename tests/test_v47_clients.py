"""Tests V47 indépendants, sur données entièrement fictives."""
import sqlite3
import tempfile
from contextlib import closing
import unittest
from pathlib import Path

from jarvis_v45_core import atomic_json
from jarvis_v47_clients import fiche_client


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
