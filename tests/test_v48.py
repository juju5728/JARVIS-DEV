"""Régressions V48 : uniquement des fichiers et clients fictifs temporaires."""

import copy

import importlib.util

from io import BytesIO

import json

from pathlib import Path

import sqlite3

import tempfile

import threading

import unittest

from unittest.mock import patch

import urllib.error

import urllib.request


from pypdf import PdfReader

from jarvis_v48_pdf import DEFAULTS, export_pdf, prepare, render_pdf, validate_settings


ROOT = Path(__file__).resolve().parents[1]

CLIENT = {'nom': 'Client Fictif Démonstration', 'adresse': 'Adresse fictive\nVille de démonstration', 'telephone': ''}



def draft():

    return {'etat': 'BROUILLON_NON_EMIS', 'document': 'Devis brouillon',

            'reference': 'DEMO-V48-001', 'cree_le': '2026-11-01T12:30:00', 'client_id': 1,

            'taux_tva_simulation': '20',

            'lignes': [{'designation': 'Remplacement mitigeur fictif', 'quantite': '1', 'unite': 'unité', 'prix_ht_centimes': 12345},

                       {'designation': 'Main-d’œuvre plomberie fictive', 'quantite': '1,5', 'unite': 'heure', 'prix_ht_centimes': 4250}]}



class PDFTests(unittest.TestCase):

    def test_a4_content_and_totals(self):

        config = dict(DEFAULTS, raison_sociale='Entreprise Fictive <Test>', siret='00000000000000',

                      mentions_tva='Mentions fictives à vérifier', conditions_reglement='Règlement fictif à 30 jours',

                      observations='Intervention fictive chauffage')

        data = draft()

        before = copy.deepcopy((data, config, CLIENT))

        raw = render_pdf(data, config, CLIENT)

        self.assertTrue(raw.startswith(b'%PDF-'))

        pages = PdfReader(BytesIO(raw)).pages

        for page in pages:

            self.assertAlmostEqual(float(page.mediabox.width), 595.2756, places=2)

            self.assertAlmostEqual(float(page.mediabox.height), 841.8898, places=2)

        content = '\n'.join(page.extract_text() for page in pages)

        for value in ('Entreprise Fictive <Test>', 'EMPLACEMENT LOGO', 'DEMO-V48-001', '01/11/2026', '01/12/2026',

                      'Désignation', 'Quantité', 'Unité', 'PU HT', 'Total HT', CLIENT['nom'], '187,20', '37,44', '224,64',

                      'SIGNATURE DU CLIENT', 'Règlement fictif', 'Intervention fictive', 'conformité', 'BROUILLON NON ÉMIS'):

            self.assertIn(value, content)

        self.assertEqual((data, config, CLIENT), before)


    def test_rounding_and_ignored_persisted_totals(self):

        for rate, expected in [('0', 0), ('5.5', 0), ('10', 1), ('20', 1)]:

            data = draft()

            data['lignes'] = [dict(data['lignes'][0], quantite='.5', prix_ht_centimes=1)] * 5

            data['taux_tva_simulation'] = rate

            data['calcul'] = {'ttc': 9999999}

            totals = prepare(data, {}, CLIENT)['calcul']

            self.assertEqual(totals, {'lignes': [1]*5, 'ht': 5, 'tva': expected, 'ttc': 5+expected})


    def test_zero_price_and_leap_year(self):

        data = draft()

        data['cree_le'] = '2028-02-28'

        data['lignes'][0]['prix_ht_centimes'] = 0

        quote = prepare(data, {'validite_jours': 1}, CLIENT)

        self.assertEqual(quote['expiration'], '29/02/2028')

        self.assertEqual(quote['calcul']['lignes'][0], 0)


    def test_multipage_table_and_footer(self):

        data = draft()

        data['lignes'] = [dict(data['lignes'][0], designation='Prestation fictive '+str(i)+' — '+('chauffage ' * 14)) for i in range(40)]

        data['lignes'][-1]['designation'] = 'DERNIÈRE PRESTATION FICTIVE'

        raw = render_pdf(data, dict(DEFAULTS, observations='Observation\n'*100), CLIENT)

        pages = PdfReader(BytesIO(raw)).pages

        self.assertGreater(len(pages), 2)

        for i, page in enumerate(pages, 1):

            text = page.extract_text()

            self.assertIn('BROUILLON NON ÉMIS', text)

            self.assertIn('Page '+str(i), text)

        table_pages = [p.extract_text() for p in pages if 'Prestation fictive' in p.extract_text()]

        self.assertTrue(all('Désignation' in text for text in table_pages))

        self.assertIn('DERNIÈRE PRESTATION FICTIVE', '\n'.join(p.extract_text() for p in pages))


    def test_long_words_and_maximum_fields(self):

        data = draft()

        data['lignes'] = [dict(data['lignes'][0], designation='x'*200, unite='u'*30)]

        raw = render_pdf(data, {key: 'x'*limit for key, limit in [('raison_sociale',120),('adresse',500),('observations',2000),('conditions_reglement',1500)]}, CLIENT)

        self.assertGreater(len(PdfReader(BytesIO(raw)).pages), 0)


    def test_invalid_settings(self):

        for setting in ([], {'inconnu': 'x'}, {'siret':'123'}, {'email':'invalide'}, {'validite_jours':True},

                        {'validite_jours':0}, {'validite_jours':366}, {'validite_jours':'30'}, {'adresse':None},

                        {'raison_sociale':'x'*121}, {'observations':'\x00'}, {'observations':'😀'}):

            with self.subTest(setting=setting), self.assertRaises(ValueError):

                validate_settings(setting)


    def test_invalid_lines(self):

        for key, value in [('quantite','NaN'),('quantite','Infinity'),('quantite','0'),('quantite','-1'),

                           ('quantite','100001'),('quantite','0.0000001'),('quantite',True),('quantite',None),

                           ('prix_ht_centimes',1.5),('prix_ht_centimes',True),('prix_ht_centimes',-1),

                           ('prix_ht_centimes',1000000001),('designation',''),('unite',''),('designation',None)]:

            data = draft()

            data['lignes'][0][key] = value

            with self.subTest(key=key, value=value), self.assertRaises(ValueError):

                prepare(data, {}, CLIENT)

        for lines in ([], [None], {}, [draft()['lignes'][0]]*41):

            data = draft(); data['lignes'] = lines

            with self.assertRaises(ValueError): prepare(data, {}, CLIENT)


    def test_invalid_dates_rate_client_and_official_states(self):

        for key, value in [('etat','EMIS'),('etat',None),('document','Devis officiel'),

                           ('document','Facture préparatoire — non émise'),('cree_le','2026-02-30'),

                           ('cree_le',None),('taux_tva_simulation','NaN'),('taux_tva_simulation','7'),('reference','')]:

            data = draft(); data[key] = value

            with self.subTest(key=key, value=value), self.assertRaises(ValueError):

                render_pdf(data, {}, CLIENT)

        for client in (None, {}, {'nom':'', 'adresse':''}):

            with self.assertRaises(ValueError): prepare(draft(), {}, client)


    def test_missing_dependency_is_actionable(self):

        import builtins

        real_import = builtins.__import__

        def without_reportlab(name, *args, **kwargs):

            if name.startswith('reportlab'):

                raise ImportError('Absence simulée')

            return real_import(name, *args, **kwargs)

        with patch('builtins.__import__', side_effect=without_reportlab):

            with self.assertRaisesRegex(RuntimeError, 'pip install'):

                render_pdf(draft(), {}, CLIENT)


    def test_atomic_export_and_error_preserves_target(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory)/'devis.pdf'

            export_pdf(path, draft(), {}, CLIENT)

            previous = path.read_bytes()

            with patch('jarvis_v48_pdf.os.replace', side_effect=OSError('Erreur simulée')):

                with self.assertRaises(OSError): export_pdf(path, draft(), {}, CLIENT)

            self.assertEqual(path.read_bytes(), previous)

            self.assertEqual(list(Path(directory).glob('*.tmp')), [])

            data = draft(); data['etat'] = 'EMIS'

            with self.assertRaises(ValueError): export_pdf(path, data, {}, CLIENT)

            self.assertEqual(path.read_bytes(), previous)

            with self.assertRaises(ValueError): export_pdf(Path(directory)/'source.json', draft(), {}, CLIENT)



class WebTests(unittest.TestCase):

    @classmethod

    def setUpClass(cls):

        cls.tmp = tempfile.TemporaryDirectory(prefix='jarvis-v48-test-')

        spec = importlib.util.spec_from_file_location('v48web', ROOT/'jarvis-business-v48-mobile.py')

        cls.web = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.web)

        base = Path(cls.tmp.name)

        for key, name in [('DB','business.db'),('DRAFTS','brouillons-v48'),('PDFS','pdf-v48'),('SETTINGS','settings.json'),('COMPANY','entreprise.json')]:

            setattr(cls.web, key, base/name)

        with sqlite3.connect(cls.web.DB) as db:

            db.executescript("CREATE TABLE clients(id INTEGER PRIMARY KEY,nom TEXT,adresse TEXT,telephone TEXT); CREATE TABLE catalogue(id INTEGER PRIMARY KEY,designation TEXT,unite TEXT,prix_centimes INTEGER,actif INTEGER); INSERT INTO clients VALUES(1,'Client Fictif V48','Adresse fictive','');")

        cls.original_db = cls.web.DB.read_bytes()

        cls.server = cls.web.ThreadingHTTPServer(('127.0.0.1',0),cls.web.Handler)

        cls.thread = threading.Thread(target=cls.server.serve_forever,daemon=True); cls.thread.start()

        cls.url = 'http://127.0.0.1:'+str(cls.server.server_port)

        cls.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


    @classmethod

    def tearDownClass(cls):

        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(); cls.tmp.cleanup()


    def request(self, path, payload=None, key=True):

        headers = {'Content-Type':'application/json'}

        if key: headers['X-Jarvis-Key'] = self.web.TOKEN

        request = urllib.request.Request(self.url+path, data=json.dumps(payload).encode() if payload is not None else None, headers=headers)

        with self.http.open(request, timeout=5) as response: return response.read()


    def payload(self):

        return {'client_id':1,'document':'Devis brouillon','lignes':[{'designation':'Mitigeur fictif','unite':'unité','quantite':'1.5','prix_ht':'1.005'}],'tva':'5.5'}


    def test_full_flow_snapshot_and_source_unchanged(self):

        config = dict(DEFAULTS, raison_sociale='Entreprise Fictive Initiale', validite_jours=15)

        self.request('/api/company', config)

        preview = json.loads(self.request('/api/preview',self.payload()))

        name = json.loads(self.request('/api/save',self.payload()))['id']

        source = self.web.DRAFTS/(name+'.json'); before = source.read_bytes()

        self.request('/api/company',dict(config,raison_sociale='Autre Entreprise Fictive'))

        url = json.loads(self.request('/api/pdf',{'id':name}))['url']

        raw = self.request(url)

        content = '\n'.join(page.extract_text() for page in PdfReader(BytesIO(raw)).pages)

        self.assertIn('Entreprise Fictive Initiale',content)

        self.assertNotIn('Autre Entreprise',content)

        self.assertIn('1,52', content); self.assertIn('0,08', content); self.assertIn('1,60', content)

        self.assertEqual(json.loads(before)['calcul'],preview)

        self.assertEqual(source.read_bytes(),before)

        self.assertEqual(self.web.DB.read_bytes(), self.original_db)

        self.assertEqual(raw, self.request('/download/'+name+'-BROUILLON.pdf'))


    def test_security_errors_and_no_official_emission(self):

        self.assertEqual(self.web.HOST,'127.0.0.1')

        for path, payload, key, status in [('/api/company',None,False,403),('/api/company',{},False,403),

                                          ('/api/company',{'validite_jours':0},True,400),

                                          ('/api/pdf',{'id':'../../source'},True,400),

                                          ('/api/pdf',{'id':'brouillon-20261101-120000-aaaaaaaa'},True,400),

                                          ('/api/emit',{},True,404)]:

            with self.subTest(path=path), self.assertRaises(urllib.error.HTTPError) as caught:

                self.request(path,payload,key)

            self.assertEqual(caught.exception.code,status); caught.exception.close()

        payload = self.payload(); payload['document'] = 'Devis officiel'

        with self.assertRaises(urllib.error.HTTPError): self.request('/api/save',payload)

        # Le statut officiel d'un JSON existant est refusé côté serveur aussi.

        self.web.DRAFTS.mkdir(exist_ok=True)

        name = 'brouillon-20261101-120000-bbbbbbbb'

        data = draft(); data['etat'] = 'EMIS'

        source = self.web.DRAFTS/(name+'.json'); source.write_text(json.dumps(data))

        with self.assertRaises(urllib.error.HTTPError): self.request('/api/pdf',{'id':name})

        self.assertFalse((self.web.PDFS/(name+'-BROUILLON.pdf')).exists())


    def test_legacy_draft_export_read_only(self):

        # Format V45/V46 sans métadonnées V48 : lecture sans migration automatique.

        data = draft(); data.pop('reference')

        name = 'brouillon-20261101-120000-cccccccc'

        self.web.DRAFTS.mkdir(exist_ok=True)

        source = self.web.DRAFTS/(name+'.json'); source.write_text(json.dumps(data))

        previous = source.read_bytes()

        self.request('/api/pdf',{'id':name})

        self.assertEqual(source.read_bytes(),previous)


    def test_corrupt_company_not_overwritten_or_used_implicitly(self):

        previous = self.web.COMPANY.read_bytes() if self.web.COMPANY.exists() else None

        try:

            self.web.COMPANY.write_text('{invalid')

            with self.assertRaises(urllib.error.HTTPError): self.request('/api/company')

            self.assertEqual(self.web.COMPANY.read_text(),'{invalid')

            with self.assertRaises(urllib.error.HTTPError): self.request('/api/save',self.payload())

        finally:

            if previous is None: self.web.COMPANY.unlink()

            else: self.web.COMPANY.write_bytes(previous)


