"""Tests V49 : PDF en mémoire, texte, pagination et absence d'effet métier."""

import unittest

from datetime import datetime, timezone

from io import BytesIO

from pathlib import Path

import tempfile


from pypdf import PdfReader


from jarvis_v49_factures_demo import creer_depuis_devis, fiche_facture

from jarvis_v49_pdf_demo import render_pdf_facture_fictive



def _devis(reference, lignes=None):

    return {

        "etat": "BROUILLON_NON_EMIS",

        "document": "Devis brouillon",

        "reference": reference,

        "cree_le": "2026-11-05T10:00:00",

        "taux_tva_simulation": "20",

        "lignes": lignes or [

            {

                "designation": "Mitigeur fictif",

                "unite": "unité",

                "quantite": "1",

                "prix_ht_centimes": 12345,

            },

            {

                "designation": "Main d oeuvre fictive",

                "unite": "heure",

                "quantite": "1,5",

                "prix_ht_centimes": 4250,

            },

        ],

    }



ENTREPRISE = {

    "raison_sociale": "Entreprise fictive V49",

    "adresse": "12 rue de la Démonstration, 57000 Metz",

    "telephone": "0300000000",

    "email": "contact@example.invalid",

}

CLIENT = {

    "nom": "Client fictif V49",

    "adresse": "1 avenue du Test, 57000 Metz",

    "telephone": "0311111111",

}



class PdfV49Tests(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory(prefix="jarvis-v49-pdf-")

        self.addCleanup(self.temp.cleanup)

        self.db = Path(self.temp.name) / "factures-demo-v49.sqlite3"

        self.instant = datetime(2026, 11, 5, tzinfo=timezone.utc)


    def creer(self, reference, lignes=None):

        return creer_depuis_devis(

            self.db, _devis(reference, lignes), ENTREPRISE, CLIENT,

            confirmation=True, instant=self.instant,

        )


    def test_pdf_extrait_les_informations_et_totaux_sans_modifier_la_facture(self):

        numero = self.creer("DEMO-DEV-PDF-001")

        avant = fiche_facture(self.db, numero)

        try:

            pdf = render_pdf_facture_fictive(self.db, numero)

        except RuntimeError as exc:

            if "ReportLab absent" in str(exc):

                self.skipTest("ReportLab absent dans cet environnement")

            raise


        self.assertTrue(pdf.startswith(b"%PDF"))

        self.assertGreater(len(pdf), 1000)

        reader = PdfReader(BytesIO(pdf))

        self.assertEqual(len(reader.pages), 1)

        texte = "\n".join(page.extract_text() or "" for page in reader.pages)

        for attendu in (

            "Entreprise fictive V49",

            "Client fictif V49",

            numero,

            "DÉMONSTRATION",

            "NON ÉMISE",

            "TOTAL TTC FICTIF",

            "224,64 €",

            "Solde fictif",

            "Page 1",

        ):

            with self.subTest(texte=attendu):

                self.assertIn(attendu, texte)

        self.assertEqual(fiche_facture(self.db, numero), avant)


    def test_pdf_longues_designations_sur_plusieurs_pages_avec_pied_de_page(self):

        designation = (

            "Remplacement fictif de canalisation, contrôle de pression et "

            "vérification des raccords — intervention de démonstration "

        ) * 2

        designation = designation[:200]

        lignes = [{

            "designation": designation,

            "unite": "heure",

            "quantite": "1",

            "prix_ht_centimes": 1000,

        } for _ in range(40)]

        numero = self.creer("DEMO-DEV-PDF-MULTI", lignes)

        avant = fiche_facture(self.db, numero)

        pdf = render_pdf_facture_fictive(self.db, numero)

        reader = PdfReader(BytesIO(pdf))


        self.assertGreaterEqual(len(reader.pages), 2)

        for index, page in enumerate(reader.pages, start=1):

            texte = page.extract_text() or ""

            with self.subTest(page=index):

                self.assertIn("NON ÉMISE", texte)

                self.assertIn("Page " + str(index), texte)

        self.assertEqual(fiche_facture(self.db, numero), avant)



if __name__ == "__main__":

    unittest.main()


