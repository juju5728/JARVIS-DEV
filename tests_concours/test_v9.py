"""Tests hors ligne : aucune participation ni requête réseau."""
from datetime import date, timedelta
import unittest

from jarvis_concours_v9_core import (
    extraire_pistes_rss, fusionner_pistes, statut_verification, url_publique,
)


def fixture():
    return b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
<item><title>Jeu concours : gagnez un voyage</title>
<link>https://organisateur.example/concours?utm_source=rss</link>
<description>Un voyage a gagner, reglement a lire</description></item>
<item><title>Win a laptop giveaway</title>
<link>https://other.example/tech</link>
<description>Worldwide entrants? Not yet checked.</description></item>
<item><title>Win a laptop giveaway</title>
<link>https://other.example/tech</link></item>
<item><title>Resultat loto casino</title>
<link>https://other.example/loto</link></item>
<item><title>Jeu concours gagnez une voiture</title>
<link>https://127.0.0.1/private</link></item>
</channel></rss>"""


class ConcoursV9Tests(unittest.TestCase):
    def test_rss_creates_only_unverified_leads(self):
        leads = extraire_pistes_rss(fixture(), "Flux fictif")
        self.assertEqual(len(leads), 2)
        self.assertEqual(leads[0]["categorie"], "Voyage")
        self.assertEqual(leads[1]["categorie"], "High-tech")
        self.assertEqual(leads[0]["url"], "https://organisateur.example/concours")
        for lead in leads:
            self.assertEqual(lead["statut"], "À vérifier")
            self.assertEqual(lead["eligibilite_france"], "Non vérifiée")
            self.assertFalse(lead["gratuit_verifie"])

    def test_urls_refuse_local_private_and_unsafe(self):
        for url in ("http://example.com/", "https://localhost/", "https://10.0.0.1/",
                    "https://[::1]/", "https://example.com:8443/", "https://a:b@example.com/",
                    "https://host.local/", "file:///etc/passwd"):
            with self.subTest(url=url):
                self.assertEqual(url_publique(url), "")
        self.assertEqual(url_publique("https://example.com/p?utm_medium=rss&a=1#frag"),
                         "https://example.com/p?a=1")

    def test_rss_size_and_xml_errors(self):
        with self.assertRaises(ValueError):
            extraire_pistes_rss(b"x" * 1_000_001, "test")
        with self.assertRaises(Exception):
            extraire_pistes_rss(b"<rss><item>", "test")

    def test_review_needs_human_proof_and_date(self):
        good = dict(
            france_autorisee=True, gratuit=True, achat_obligatoire=False,
            frais=False, reglement_url="https://organisateur.example/reglement",
            date_limite=(date(2026, 11, 1) + timedelta(days=20)).isoformat(),
            preuve="Article 3 : residents en France autorises, participation sans achat.",
            verification_humaine=True, aujourd_hui=date(2026, 11, 1),
        )
        self.assertEqual(statut_verification(**good)[0], "Confirmé manuellement")
        for changes in (
            {"verification_humaine": False}, {"preuve": ""}, {"reglement_url": ""},
            {"france_autorisee": None}, {"gratuit": None}, {"frais": None},
            {"date_limite": ""},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(statut_verification(**(good | changes))[0], "À vérifier")
        for changes in (
            {"france_autorisee": False}, {"gratuit": False},
            {"achat_obligatoire": True}, {"frais": True},
            {"date_limite": "2026-10-30"},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(statut_verification(**(good | changes))[0], "Exclu")

    def test_review_rejects_bad_deadline(self):
        args = dict(france_autorisee=True, gratuit=True, achat_obligatoire=False,
                    frais=False, reglement_url="https://example.com/rules",
                    date_limite="2026-02-30", preuve="conditions fictives contrôlées",
                    verification_humaine=True, aujourd_hui=date(2026, 1, 1))
        self.assertEqual(statut_verification(**args)[0], "À vérifier")

    def test_merge_does_not_overwrite_human_review(self):
        existing = [{"url": "https://organisateur.example/concours",
                     "statut": "Confirmé manuellement", "preuve": "Texte vérifié"}]
        merged = fusionner_pistes(existing, extraire_pistes_rss(fixture(), "Flux"))
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0]["statut"], "Confirmé manuellement")
        self.assertEqual(merged[0]["preuve"], "Texte vérifié")


if __name__ == "__main__":
    unittest.main()
