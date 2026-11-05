"""Tests de rendu V49 : PDF en mémoire, aucune émission."""
import unittest
from datetime import datetime, timezone
from pathlib import Path
import tempfile

from jarvis_v49_factures_demo import creer_depuis_devis, fiche_facture
from jarvis_v49_pdf_demo import render_pdf_facture_fictive


class PdfV49Tests(unittest.TestCase):
    def test_pdf_est_en_memoire_et_ne_modifie_pas_la_facture(self):
        with tempfile.TemporaryDirectory(prefix="jarvis-v49-pdf-") as tmp:
            db = Path(tmp) / "factures-demo-v49.sqlite3"
            devis = {
                "etat": "BROUILLON_NON_EMIS", "document": "Devis brouillon",
                "reference": "DEMO-DEV-PDF-001", "cree_le": "2026-11-05T10:00:00",
                "taux_tva_simulation": "20",
                "lignes": [{"designation": "Prestation fictive", "unite": "heure",
                            "quantite": "2", "prix_ht_centimes": 5000}],
            }
            entreprise = {"raison_sociale": "Entreprise fictive V49"}
            client = {"nom": "Client fictif V49", "adresse": "Adresse fictive", "telephone": ""}
            numero = creer_depuis_devis(db, devis, entreprise, client, confirmation=True,
                                        instant=datetime(2026, 11, 5, tzinfo=timezone.utc))
            avant = fiche_facture(db, numero)
            try:
                pdf = render_pdf_facture_fictive(db, numero)
            except RuntimeError as exc:
                if "ReportLab absent" in str(exc):
                    self.skipTest("ReportLab absent dans cet environnement")
                raise
            self.assertTrue(pdf.startswith(b"%PDF"))
            self.assertGreater(len(pdf), 1000)
            self.assertEqual(fiche_facture(db, numero), avant)


if __name__ == "__main__":
    unittest.main()
