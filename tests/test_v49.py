"""Tests V49 exclusivement sur base temporaire et données fictives."""

from concurrent.futures import ThreadPoolExecutor

from datetime import datetime, timezone

from contextlib import closing

import copy

from pathlib import Path

import sqlite3

import tempfile

import unittest


from jarvis_v49_factures_demo import (

    creer_depuis_devis, fiche_facture, enregistrer_paiement_fictif, preparer_avoir_fictif,

)


CLIENT = {'nom': 'Client Fictif V49', 'adresse': 'Adresse fictive', 'telephone': ''}

ENTREPRISE = {'raison_sociale': 'Artisan fictif V49'}



def devis(n=1):

    return {

        'etat': 'BROUILLON_NON_EMIS', 'document': 'Devis brouillon',

        'reference': f'DEMO-DEV-{n:04d}', 'cree_le': '2026-11-01T12:30:00',

        'taux_tva_simulation': '20',

        'lignes': [

            {'designation': 'Mitigeur fictif', 'unite': 'unité', 'quantite': '1', 'prix_ht_centimes': 12345},

            {'designation': 'Main d oeuvre fictive', 'unite': 'heure', 'quantite': '1,5', 'prix_ht_centimes': 4250},

        ],

    }



class FacturesV49Tests(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory(prefix='jarvis-v49-')

        self.addCleanup(self.temp.cleanup)

        self.db = Path(self.temp.name) / 'factures-demo-v49.sqlite3'

        self.now = datetime(2026, 11, 2, 2, 0, tzinfo=timezone.utc)


    def creer(self, n=1, **options):

        return creer_depuis_devis(self.db, devis(n), ENTREPRISE, CLIENT,

                                 confirmation=True, instant=self.now, **options)


    def test_creation_recalcule_et_fige_devis(self):

        source, client, entreprise = devis(), copy.deepcopy(CLIENT), copy.deepcopy(ENTREPRISE)

        source['calcul'] = {'ttc': 999999}

        avant = copy.deepcopy((source, client, entreprise))

        numero = creer_depuis_devis(self.db, source, entreprise, client, confirmation=True, instant=self.now)

        self.assertEqual(numero, 'DEMO-FAC-2026-000001')

        fiche = fiche_facture(self.db, numero)

        self.assertEqual(fiche['calcul'], {'lignes': [12345, 6375], 'ht': 18720, 'tva': 3744, 'ttc': 22464})

        self.assertEqual(fiche['type'], 'FACTURE_FICTIVE_NON_EMISE')

        self.assertEqual(fiche['statut_paiement_demo'], 'NON_PAYEE_FICTIVEMENT')

        self.assertEqual((source, client, entreprise), avant)

        client['nom'] = 'Changé après création'

        self.assertEqual(fiche_facture(self.db, numero)['snapshot_v48']['client']['nom'], 'Client Fictif V49')


    def test_validation_humaine_obligatoire_et_devis_non_emis(self):

        with self.assertRaisesRegex(ValueError, 'Confirmation'):

            creer_depuis_devis(self.db, devis(), ENTREPRISE, CLIENT)

        for key, value in [('etat', 'EMIS'), ('document', 'Facture officielle'),

                           ('reference', '../sortie'), ('taux_tva_simulation', '7')]:

            d = devis(); d[key] = value

            with self.subTest(key=key), self.assertRaises(ValueError):

                creer_depuis_devis(self.db, d, ENTREPRISE, CLIENT, confirmation=True, instant=self.now)

        self.assertFalse(self.db.exists())


    def test_numero_unique_et_devis_non_reconvertible(self):

        self.assertEqual(self.creer(1), 'DEMO-FAC-2026-000001')

        with self.assertRaisesRegex(ValueError, 'déjà'):

            self.creer(1)

        self.assertEqual(self.creer(2), 'DEMO-FAC-2026-000002')

        self.assertEqual(fiche_facture(self.db, 'DEMO-FAC-2026-000002')['source_devis'], 'DEMO-DEV-0002')


    def test_persistance_apres_reouverture(self):

        numero = self.creer()

        with closing(sqlite3.connect(self.db)) as db:

            self.assertEqual(db.execute('SELECT count(*) FROM factures_demo').fetchone()[0], 1)

        self.assertEqual(fiche_facture(self.db, numero)['calcul']['ttc'], 22464)


    def test_numero_unique_en_parallele(self):

        with ThreadPoolExecutor(max_workers=5) as pool:

            numeros = list(pool.map(self.creer, range(1, 13)))

        self.assertEqual(len(set(numeros)), 12)

        self.assertEqual(set(numeros), {f'DEMO-FAC-2026-{n:06d}' for n in range(1, 13)})


    def test_paiements_partiels_et_complets(self):

        numero = self.creer()

        enregistrer_paiement_fictif(self.db, numero, 10000, confirmation=True, commentaire='Simulation')

        fiche = fiche_facture(self.db, numero)

        self.assertEqual(fiche['solde_fictif_centimes'], 12464)

        self.assertEqual(fiche['statut_paiement_demo'], 'PARTIEL_FICTIF')

        enregistrer_paiement_fictif(self.db, numero, 12464, confirmation=True)

        fiche = fiche_facture(self.db, numero)

        self.assertEqual(fiche['solde_fictif_centimes'], 0)

        self.assertEqual(fiche['statut_paiement_demo'], 'PAYEE_FICTIVEMENT')

        self.assertEqual(len(fiche['paiements_demo']), 2)


    def test_paiements_refuses_et_aucun_effet(self):

        numero = self.creer()

        for montant in [0, -1, True, 22465, 1.5, '100']:

            with self.subTest(montant=montant), self.assertRaises(ValueError):

                enregistrer_paiement_fictif(self.db, numero, montant, confirmation=True)

        with self.assertRaisesRegex(ValueError, 'Confirmation'):

            enregistrer_paiement_fictif(self.db, numero, 10)

        with self.assertRaises(ValueError):

            enregistrer_paiement_fictif(self.db, numero, 10, confirmation=True, commentaire='\n')

        self.assertEqual(fiche_facture(self.db, numero)['paiements_demo'], [])


    def test_paiements_concurrents_sans_depassement(self):

        numero = self.creer()

        def tentative(_):

            try:

                enregistrer_paiement_fictif(self.db, numero, 10000, confirmation=True)

                return True

            except ValueError:

                return False

        with ThreadPoolExecutor(max_workers=4) as pool:

            resultats = list(pool.map(tentative, range(4)))

        self.assertEqual(sum(resultats), 2)

        self.assertEqual(fiche_facture(self.db, numero)['solde_fictif_centimes'], 2464)


    def test_avoir_seulement_preparatoire(self):

        numero = self.creer()

        avoir = preparer_avoir_fictif(self.db, numero)

        self.assertEqual(avoir['etat'], 'A_ETUDIER_MANUELLEMENT')

        self.assertEqual(avoir['montant_initial_ttc_centimes'], 22464)

        with closing(sqlite3.connect(self.db)) as db:

            self.assertEqual(db.execute('SELECT count(*) FROM factures_demo').fetchone()[0], 1)

            self.assertEqual(db.execute('SELECT count(*) FROM numeros_demo').fetchone()[0], 1)


    def test_base_sqlite_preexistante_refusee_sans_modification(self):

        # Une base étrangère portant le nom attendu ne doit jamais être migrée.

        with closing(sqlite3.connect(self.db)) as db:

            with db:

                db.execute('CREATE TABLE donnees_existantes (valeur TEXT NOT NULL)')

                db.execute('INSERT INTO donnees_existantes VALUES (?)', ('A préserver',))

        avant = self.db.read_bytes()

        with self.assertRaisesRegex(ValueError, 'marqueur V49 absent'):

            self.creer()

        self.assertEqual(self.db.read_bytes(), avant)

        with closing(sqlite3.connect(self.db)) as db:

            self.assertEqual(db.execute('SELECT valeur FROM donnees_existantes').fetchone()[0], 'A préserver')


    def test_fichier_non_sqlite_preexistant_refuse_sans_modification(self):

        contenu = b'FICHIER EXISTANT A PRESERVER - PAS UNE BASE V49'

        self.db.write_bytes(contenu)

        with self.assertRaisesRegex(ValueError, 'SQLite V49'):

            self.creer()

        self.assertEqual(self.db.read_bytes(), contenu)


    def test_marqueur_v49_pose_sur_registre_neuf(self):

        self.creer()

        with closing(sqlite3.connect(self.db)) as db:

            self.assertEqual(db.execute('PRAGMA application_id').fetchone()[0], 1247163449)

            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 49)


    def test_windows_fermeture_connexion_et_suppression_base(self):

        """Windows : un fichier SQLite fermé doit pouvoir être supprimé immédiatement."""

        numero = self.creer()

        self.assertEqual(fiche_facture(self.db, numero)['numero'], numero)

        with closing(sqlite3.connect(self.db)) as db:

            self.assertEqual(db.execute('SELECT COUNT(*) FROM factures_demo').fetchone()[0], 1)

        self.db.unlink()

        self.assertFalse(self.db.exists())


    def test_windows_fermeture_apres_exception(self):

        """Les lectures, validations refusées et transactions n'immobilisent pas le fichier."""

        numero = self.creer()

        with self.assertRaisesRegex(ValueError, 'supérieur au solde'):

            enregistrer_paiement_fictif(self.db, numero, 22465, confirmation=True)

        with self.assertRaisesRegex(ValueError, 'introuvable'):

            fiche_facture(self.db, 'DEMO-FAC-2026-999999')

        with closing(sqlite3.connect(self.db)) as db:

            self.assertEqual(db.execute('SELECT COUNT(*) FROM paiements_demo').fetchone()[0], 0)

        self.db.unlink()

        self.assertFalse(self.db.exists())


    def test_chemin_avec_segment_parent_refuse_avant_creation(self):

        unsafe = (Path(self.temp.name) / "absent" / ".." / "v49-demo-ui"

                  / "factures-demo-v49.sqlite3")

        with self.assertRaisesRegex(ValueError, r"segments '\.\.'"):

            creer_depuis_devis(

                unsafe, devis(4), ENTREPRISE, CLIENT,

                confirmation=True, instant=self.now,

            )

        self.assertFalse(self.db.exists())


    def test_chemin_symbolique_refuse(self):

        cible = Path(self.temp.name) / 'cible.sqlite3'

        lien = Path(self.temp.name) / 'factures-demo-v49.sqlite3'

        try:

            lien.symlink_to(cible)

        except (OSError, NotImplementedError):

            self.skipTest('Liens symboliques indisponibles dans cet environnement')

        with self.assertRaisesRegex(ValueError, 'symbolique'):

            creer_depuis_devis(lien, devis(), ENTREPRISE, CLIENT, confirmation=True, instant=self.now)

        self.assertFalse(cible.exists())


    def test_dossier_parent_symbolique_refuse(self):

        numero = self.creer()

        alias = Path(self.temp.name) / 'dossier-alias'

        try:

            alias.symlink_to(self.db.parent, target_is_directory=True)

        except (OSError, NotImplementedError):

            self.skipTest('Liens symboliques de dossier indisponibles dans cet environnement')

        linked_db = alias / self.db.name

        before = self.db.read_bytes()

        with self.assertRaisesRegex(ValueError, 'symbolique'):

            fiche_facture(linked_db, numero)

        with self.assertRaisesRegex(ValueError, 'symbolique'):

            creer_depuis_devis(linked_db, devis(2), ENTREPRISE, CLIENT,

                               confirmation=True, instant=self.now)

        self.assertEqual(self.db.read_bytes(), before)


    def test_donnees_non_explicitement_fictives_refusees(self):

        cases = []

        real_reference = devis()

        real_reference['reference'] = 'DEV-2026-000001'

        cases.append((real_reference, ENTREPRISE, CLIENT))

        cases.append((devis(2), ENTREPRISE, {'nom': 'Client réel', 'adresse': 'Adresse', 'telephone': ''}))

        cases.append((devis(3), {'raison_sociale': 'Atelier plomberie', 'adresse': ''}, CLIENT))

        for source, company, customer in cases:

            with self.subTest(reference=source['reference'], client=customer['nom'],

                              entreprise=company['raison_sociale']), self.assertRaises(ValueError):

                creer_depuis_devis(self.db, source, company, customer,

                                   confirmation=True, instant=self.now)

        self.assertFalse(self.db.exists())


    def test_chemin_base_separe_et_numero_invalide(self):

        with self.assertRaises(ValueError):

            creer_depuis_devis(Path(self.temp.name)/'business.sqlite3', devis(), ENTREPRISE, CLIENT,

                              confirmation=True, instant=self.now)

        with self.assertRaises(ValueError):

            fiche_facture(self.db, '../../facture')

        with self.assertRaises(ValueError):

            fiche_facture(self.db, 'DEMO-FAC-2026-999999')

        self.assertFalse(self.db.exists())


    def test_historique_fictif_et_soldes(self):

        from jarvis_v49_factures_demo import historique_factures_fictives

        with self.assertRaises(ValueError):

            historique_factures_fictives(self.db)

        a = self.creer(1)

        b = self.creer(2)

        enregistrer_paiement_fictif(self.db, a, 10000, confirmation=True)

        historique = historique_factures_fictives(self.db)

        self.assertEqual({ligne['numero'] for ligne in historique}, {a, b})

        index = {ligne['numero']: ligne for ligne in historique}

        self.assertEqual(index[a]['solde_fictif_centimes'], 12464)

        self.assertEqual(index[a]['statut_paiement_demo'], 'PARTIEL_FICTIF')

        self.assertEqual(index[b]['solde_fictif_centimes'], 22464)

        self.assertEqual(index[b]['statut_paiement_demo'], 'NON_PAYEE_FICTIVEMENT')

        self.assertEqual(historique_factures_fictives(self.db), historique)



if __name__ == '__main__':

    unittest.main()


