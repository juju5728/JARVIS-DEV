"""Tests hors ligne : aucune participation ni requête réseau."""
from datetime import date, timedelta
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest
import jarvis_concours_v9 as runner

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
        with self.assertRaisesRegex(ValueError, "DTD"):
            extraire_pistes_rss(b"<!DOCTYPE rss><rss/>", "test")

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


    def test_review_keeps_non_string_deadlines_unverified(self):
        base = dict(
            france_autorisee=True, gratuit=True, achat_obligatoire=False,
            frais=False, reglement_url="https://organisateur.example/reglement",
            date_limite="2026-12-01",
            preuve="Règlement officiel contrôlé manuellement.",
            verification_humaine=True, aujourd_hui=date(2026, 11, 21),
        )
        for invalid in (None, 123, [], {}):
            with self.subTest(date_limite=invalid):
                status, reason = statut_verification(**(base | {"date_limite": invalid}))
                self.assertEqual(status, "À vérifier")

    def test_collector_offline_mock_preserves_existing_review(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "v9-pistes.json"
            existing = [{"url": "https://organisateur.example/concours",
                         "statut": "Confirmé manuellement", "preuve": "Texte du règlement"}]
            runner.sauvegarder(output, existing)
            with patch.object(runner, "OUTPUT", output), patch.object(
                runner, "lire_flux_public", return_value=fixture()
            ) as fetch:
                count, errors = runner.rechercher()
            self.assertEqual(count, 1)
            self.assertEqual(errors, [])
            self.assertEqual(fetch.call_count, 3)
            stored = runner.lire_pistes(output)
            self.assertEqual(stored[0]["statut"], "Confirmé manuellement")
            self.assertEqual(len(stored), 2)

    def test_collector_continues_after_malformed_rss_feed(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "v9-pistes.json"
            feeds = [b"<rss><channel>", fixture(), b"<?xml version='1.0'?><rss><channel/></rss>"]
            with patch.object(runner, "OUTPUT", output), patch.object(
                runner, "lire_flux_public", side_effect=feeds
            ):
                count, errors = runner.rechercher()
            self.assertEqual(count, 2)
            self.assertEqual(len(errors), 1)
            self.assertTrue(errors[0].startswith("France : ParseError"))
            self.assertEqual(len(runner.lire_pistes(output)), 2)

    def test_collector_refuses_unapproved_feed(self):
        with self.assertRaises(ValueError):
            runner.lire_flux_public("https://localhost/feed.xml")
        with self.assertRaises(ValueError):
            runner.lire_flux_public("https://example.com/rss")
        with self.assertRaises(ValueError):
            runner.lire_flux_public("https://user@news.google.com/rss")

    def test_collector_empty_results_preserves_existing_file_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "v9-pistes.json"
            existing = [{"url": "https://organisateur.example/concours",
                         "statut": "Confirmé manuellement", "preuve": "Contrôle humain conservé"}]
            runner.sauvegarder(output, existing)
            before = output.read_bytes()
            empty_feed = b"<?xml version='1.0'?><rss><channel/></rss>"
            with patch.object(runner, "OUTPUT", output), patch.object(
                runner, "lire_flux_public", return_value=empty_feed
            ):
                count, errors = runner.rechercher()
            self.assertEqual(count, 0)
            self.assertEqual(errors, [])
            self.assertEqual(output.read_bytes(), before)

    def test_collector_refuses_corrupt_existing_file_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "v9-pistes.json"
            contenu = b'{"fiche": [json invalide'
            output.write_bytes(contenu)
            with patch.object(runner, "OUTPUT", output), patch.object(
                runner, "lire_flux_public", return_value=fixture()
            ):
                with self.assertRaises(ValueError):
                    runner.rechercher()
            self.assertEqual(output.read_bytes(), contenu)

    def test_atomic_save_failure_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "v9-pistes.json"
            runner.sauvegarder(output, [{"statut": "Confirmé manuellement"}])
            before = output.read_bytes()
            with self.assertRaises(TypeError):
                runner.sauvegarder(output, [object()])
            self.assertEqual(output.read_bytes(), before)
            self.assertEqual(list(output.parent.glob(".v9-*.tmp")), [])

    def test_lire_pistes_refuse_un_lien_symbolique_sans_lire_la_cible(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "donnees-privees.json"
            target.write_text('[{"note":"ne pas importer"}]', encoding="utf-8")
            link = root / "v9-pistes.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Liens symboliques indisponibles dans cet environnement")
            before = target.read_bytes()
            with self.assertRaisesRegex(ValueError, "symbolique"):
                runner.lire_pistes(link)
            with patch.object(runner, "OUTPUT", link), patch.object(
                runner, "lire_flux_public", return_value=fixture()
            ):
                with self.assertRaisesRegex(ValueError, "symbolique"):
                    runner.rechercher()
            self.assertTrue(link.is_symlink())
            self.assertEqual(target.read_bytes(), before)

    def test_sauvegarder_refuse_un_lien_symbolique_et_son_dossier_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "cible.json"
            target.write_text('{"a_preserver":true}', encoding="utf-8")
            link = root / "v9-pistes.json"
            linked_dir = root / "dossier-lie"
            real_dir = root / "dossier-reel"
            real_dir.mkdir()
            try:
                link.symlink_to(target)
                linked_dir.symlink_to(real_dir, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Liens symboliques indisponibles dans cet environnement")
            before = target.read_bytes()
            with self.assertRaisesRegex(ValueError, "symbolique"):
                runner.sauvegarder(link, [{"statut": "À vérifier"}])
            with self.assertRaisesRegex(ValueError, "symbolique"):
                runner.sauvegarder(linked_dir / "v9-pistes.json", [])
            self.assertTrue(link.is_symlink())
            self.assertEqual(target.read_bytes(), before)
            self.assertFalse((real_dir / "v9-pistes.json").exists())

    def test_lire_et_sauvegarder_refusent_un_ancetre_symbolique(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            real_dir = root / "dossier-reel"
            nested = real_dir / "sous-dossier"
            nested.mkdir(parents=True)
            existing = nested / "v9-pistes.json"
            existing.write_text('[{"statut":"Confirmé manuellement"}]', encoding="utf-8")
            alias = root / "dossier-alias"
            try:
                alias.symlink_to(real_dir, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Liens symboliques de dossier indisponibles dans cet environnement")
            before = existing.read_bytes()
            linked_existing = alias / "sous-dossier" / "v9-pistes.json"
            with self.assertRaisesRegex(ValueError, "symbolique"):
                runner.lire_pistes(linked_existing)
            linked_new = alias / "nouveau" / "v9-pistes.json"
            with self.assertRaisesRegex(ValueError, "symbolique"):
                runner.sauvegarder(linked_new, [{"statut": "À vérifier"}])
            self.assertEqual(existing.read_bytes(), before)
            self.assertFalse((real_dir / "nouveau").exists())

    def test_lire_et_sauvegarder_refusent_les_segments_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            safe_dir = root / "safe"
            safe_dir.mkdir()
            target = safe_dir / "v9-pistes.json"
            target.write_text('[{"statut":"À vérifier"}]', encoding="utf-8")
            before = target.read_bytes()
            unsafe = root / "absent" / ".." / "safe" / "v9-pistes.json"
            with self.assertRaisesRegex(ValueError, r"segments '\.\.'"):
                runner.lire_pistes(unsafe)
            with self.assertRaisesRegex(ValueError, r"segments '\.\.'"):
                runner.sauvegarder(unsafe, [{"statut": "À vérifier", "titre": "Nouvelle piste fictive"}])
            self.assertEqual(target.read_bytes(), before)
            self.assertFalse((root / "absent").exists())

    def test_merge_does_not_overwrite_human_review(self):
        existing = [{"url": "https://organisateur.example/concours",
                     "statut": "Confirmé manuellement", "preuve": "Texte vérifié"}]
        merged = fusionner_pistes(existing, extraire_pistes_rss(fixture(), "Flux"))
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0]["statut"], "Confirmé manuellement")
        self.assertEqual(merged[0]["preuve"], "Texte vérifié")

    def test_merge_preserves_legacy_records_even_with_invalid_urls(self):
        # Un ancien contrôle manuel ne doit jamais disparaître après une collecte.
        old = [
            {"url": "http://ancien.example/concours", "statut": "Confirmé manuellement",
             "preuve": "Historique fictif, ne pas effacer"},
            {"url": "https://organisateur.example/concours?utm_source=old",
             "statut": "À vérifier", "note": "Ancienne fiche"},
        ]
        merged = fusionner_pistes(old, extraire_pistes_rss(fixture(), "Flux"))
        self.assertEqual(len(merged), 3)
        self.assertEqual(merged[:2], old)
        self.assertEqual(merged[2]["url"], "https://other.example/tech")
        self.assertEqual(old[0]["preuve"], "Historique fictif, ne pas effacer")

    def test_merge_rejects_corrupt_existing_without_silent_loss(self):
        with self.assertRaises(ValueError):
            fusionner_pistes([{"url": "https://example.com"}, None], [])
        with self.assertRaises(ValueError):
            fusionner_pistes([], None)


if __name__ == "__main__":
    unittest.main()
