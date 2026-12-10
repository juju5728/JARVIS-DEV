"""Tests reproductibles exclusivement sur données fictives temporaires."""

import concurrent.futures

import importlib.util

import json

import multiprocessing

import os

from pathlib import Path

import sqlite3

import tempfile

import threading

import unittest

import urllib.request

import urllib.error

from decimal import Decimal


ROOT = Path(__file__).resolve().parents[1]

TEMP = tempfile.TemporaryDirectory(prefix='jarvis-v45-test-')

os.environ['JARVIS_V45_DATA_DIR'] = TEMP.name

import jarvis_v45_core as core



def module(name, filename):

    spec=importlib.util.spec_from_file_location(name,ROOT/filename)

    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

    return mod



def writer(path, count, barrier=None):

    from jarvis_v45_core import atomic_json

    if barrier is not None:barrier.wait(timeout=20)

    for i in range(count):atomic_json(Path(path),{'iteration':i,'fictif':'x'*1000})



def increment_locked(path, count):

    from jarvis_v45_core import lock

    path=Path(path)

    for _ in range(count):

        with lock(path.with_suffix('.lock')):

            value=int(path.read_text(encoding='utf-8'))

            path.write_text(str(value+1),encoding='utf-8')



class V45Tests(unittest.TestCase):

    @classmethod

    def setUpClass(cls):

        with core.sqlite_connection(core.DB, readonly=False) as db:

            db.executescript("CREATE TABLE clients(id INTEGER PRIMARY KEY,nom TEXT,telephone TEXT,adresse TEXT); CREATE TABLE catalogue(id INTEGER PRIMARY KEY,designation TEXT,unite TEXT,prix_centimes INTEGER,actif INTEGER); INSERT INTO clients VALUES(1,'Client Fictif','','Adresse de démonstration'); INSERT INTO catalogue VALUES(1,'Main œuvre','heure',100,1);")

        cls.web=module('v45web','jarvis-business-v45-mobile.py')

        cls.pdf=module('v45pdf','jarvis-business-v45-pdf.py')

        cls.server=cls.web.ThreadingHTTPServer(('127.0.0.1',0),cls.web.Handler)

        cls.server.daemon_threads=False  # server_close attend aussi les requêtes actives

        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()

        cls.url='http://127.0.0.1:'+str(cls.server.server_port)

        # Ne pas envoyer les requêtes loopback au proxy Cloud.

        cls.http=urllib.request.build_opener(urllib.request.ProxyHandler({}))


    @classmethod

    def tearDownClass(cls):

        cls.server.shutdown();cls.server.server_close();cls.thread.join()

        TEMP.cleanup()


    def request(self,path,payload=None,authorized=True):

        headers={'Content-Type':'application/json'}

        if authorized:headers['X-Jarvis-Key']=self.web.TOKEN

        req=urllib.request.Request(self.url+path,data=json.dumps(payload).encode() if payload is not None else None,headers=headers)

        with self.http.open(req,timeout=5) as response:return response.read()


    def payload(self):

        return {'client_id':1,'document':'Devis brouillon','email_destinataire':'test@example.invalid','lignes':[{'designation':'Prestation fictive','unite':'heure','quantite':'1,5','prix_ht':'1,005'}],'tva':'5.5'}


    def test_rounding_vectors(self):

        for price,q,vat,expected in [('1.005','1.5','5.5',(152,8,160)),('0.01','0.5','20',(1,0,1)),('0.05','1','10',(5,1,6)),('2.675','3','20',(804,161,965)),('0','2','0',(0,0,0))]:

            with self.subTest(price=price,q=q,vat=vat):

                payload=self.payload();payload['lignes'][0].update(prix_ht=price,quantite=q);payload['tva']=vat

                _,lines,rate=self.web.validate(payload)

                self.assertEqual(self.pdf.calc(lines,Decimal(rate)),expected)

                preview=json.loads(self.request('/api/preview',payload))

                self.assertEqual(tuple(preview[k] for k in ('ht','tva','ttc')),expected)


    def test_line_then_invoice_rounding(self):

        rows=[{'quantite':'.5','prix_ht_centimes':1}]*3

        self.assertEqual(core.calculate(rows,'20'),{'lignes':[1,1,1],'ht':3,'tva':1,'ttc':4})


    def test_end_to_end_pdf(self):

        from pypdf import PdfReader

        payload=self.payload()

        preview=json.loads(self.request('/api/preview',payload))

        name=json.loads(self.request('/api/save',payload))['id']

        saved=core.read_json(self.web.DRAFTS/(name+'.json'))

        self.assertEqual(saved['calcul'],preview)

        result=json.loads(self.request('/api/pdf',{'id':name}))

        raw=self.request(result['url']);self.assertTrue(raw.startswith(b'%PDF-'))

        from io import BytesIO

        text='\n'.join(page.extract_text() for page in PdfReader(BytesIO(raw)).pages)

        for value in ('Client Fictif','1,52','0,08','1,60','BROUILLON'):self.assertIn(value,text)

        self.assertEqual(self.web.DB,self.pdf.DB)

        self.assertEqual(self.web.DB,core.DB)

        self.assertEqual(raw,self.request('/download/'+name+'-BROUILLON.pdf'))


    def test_validation(self):

        for field,value in [('quantite','NaN'),('prix_ht','Infinity'),('quantite','0'),('prix_ht','-1'),('quantite','100001')]:

            p=self.payload();p['lignes'][0][field]=value

            with self.subTest(field=field,value=value),self.assertRaises(urllib.error.HTTPError) as err:self.request('/api/preview',p)

            self.assertEqual(err.exception.code,400)

        for value in ([],{'id':'../../outside'}):

            with self.assertRaises(urllib.error.HTTPError):self.request('/api/pdf',value)


    def test_auth_health_and_limits(self):

        with self.assertRaises(urllib.error.HTTPError) as err:self.request('/health',authorized=False)

        self.assertEqual(err.exception.code,403)

        self.assertEqual(json.loads(self.request('/health'))['status'],'ok')

        with self.assertRaises(urllib.error.HTTPError) as err:self.request('/api/save',{'large':'x'*61000})

        self.assertEqual(err.exception.code,400)

        self.assertEqual(self.web.HOST,'127.0.0.1')


    def test_concurrent_threads_and_readers(self):

        path=Path(TEMP.name)/'thread.json';core.atomic_json(path,{'iteration':0,'fictif':'x'*1000})

        with concurrent.futures.ThreadPoolExecutor(max_workers=9) as pool:

            futures=[pool.submit(writer,str(path),30) for _ in range(8)]

            while any(not f.done() for f in futures):

                self.assertEqual(len(core.read_json(path)['fictif']),1000)

            for f in futures:f.result()

        self.assertFalse(list(path.parent.glob('.thread.json*.tmp')))


    def test_concurrent_processes(self):

        path=Path(TEMP.name)/'process.json'

        # spawn importe ce fichier sans fixture DB: passer uniquement le chemin ciblé.

        processes=[multiprocessing.get_context('spawn').Process(target=writer,args=(str(path),20)) for _ in range(4)]

        for p in processes:p.start()

        for p in processes:p.join(20);self.assertEqual(p.exitcode,0)

        self.assertEqual(core.read_json(path)['iteration'],19)


    def test_failed_replace_preserves_previous_json(self):

        from unittest.mock import patch

        path=Path(TEMP.name)/'failure.json';core.atomic_json(path,{'old':True})

        with patch('jarvis_v45_core.os.replace',side_effect=OSError('simulated failure')):

            with self.assertRaises(OSError):core.atomic_json(path,{'new':True})

        self.assertEqual(core.read_json(path),{'old':True})

        self.assertFalse(list(path.parent.glob('.failure.json*.tmp')))


    def test_concurrent_http_settings_and_drafts(self):

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:

            results=list(pool.map(lambda i:json.loads(self.request('/api/settings',{'tarif_horaire_ht':str(i)})),range(12)))

            self.assertEqual([r['tarif_horaire_ht'] for r in results],[str(i) for i in range(12)])

            saved=list(pool.map(lambda _:json.loads(self.request('/api/save',self.payload()))['id'],range(12)))

        self.assertEqual(len(set(saved)),12)

        for name in saved:self.assertEqual(core.read_json(self.web.DRAFTS/(name+'.json'))['calcul']['ttc'],160)


    def test_paths_independent_of_working_directory(self):

        import subprocess,sys

        result=subprocess.run([sys.executable,'-c',"import sys;sys.path.insert(0,sys.argv[1]);import jarvis_v45_core as c;print(c.DB)",str(ROOT)],cwd=TEMP.name,capture_output=True,text=True,check=True)

        self.assertEqual(Path(result.stdout.strip()),core.DB)


    def test_demo_and_health_commands(self):

        import subprocess,sys

        with tempfile.TemporaryDirectory(prefix='jarvis-demo-') as demo:

            env=dict(os.environ,JARVIS_V45_DATA_DIR=demo)

            def run(script):return subprocess.run([sys.executable,str(ROOT/script)],env=env,capture_output=True,text=True)

            self.assertNotEqual(run('jarvis_v45_health.py').returncode,0)

            self.assertEqual(run('jarvis_v45_demo.py').returncode,0)

            self.assertEqual(run('jarvis_v45_health.py').returncode,0)

            before=(Path(demo)/'business.db').read_bytes()

            self.assertNotEqual(run('jarvis_v45_demo.py').returncode,0)

            self.assertEqual((Path(demo)/'business.db').read_bytes(),before)


    def test_reader_waits_for_writer_lock(self):

        path=Path(TEMP.name)/'held.json';core.atomic_json(path,{'version':1})

        started=threading.Event();finished=threading.Event()

        def read():

            started.set()

            result=core.read_json(path)

            finished.set()

            return result

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:

            with core.lock(path.with_suffix('.json.lock')):

                future=pool.submit(read)

                self.assertTrue(started.wait(5))

                self.assertFalse(finished.wait(.1),'Le lecteur doit attendre le verrou')

            self.assertEqual(future.result(timeout=5),{'version':1})


    def test_process_readers_and_writers(self):

        path=Path(TEMP.name)/'shared.json';core.atomic_json(path,{'iteration':0,'fictif':'x'*1000})

        ctx=multiprocessing.get_context('spawn')

        barrier=ctx.Barrier(5)

        processes=[ctx.Process(target=writer,args=(str(path),40,barrier)) for _ in range(4)]

        try:

            for process in processes:process.start()

            barrier.wait(timeout=20)

            for _ in range(100):self.assertEqual(len(core.read_json(path)['fictif']),1000)

            for process in processes:

                process.join(30);self.assertEqual(process.exitcode,0)

        finally:

            for process in processes:

                if process.is_alive():process.terminate();process.join(5)

                process.close()

        self.assertFalse(list(path.parent.glob('.shared.json*.tmp')))


    def test_process_lock_excludes_simultaneous_updates(self):

        path=Path(TEMP.name)/'counter.txt';path.write_text('0',encoding='utf-8')

        ctx=multiprocessing.get_context('spawn')

        processes=[ctx.Process(target=increment_locked,args=(str(path),30)) for _ in range(4)]

        try:

            for process in processes:process.start()

            for process in processes:

                process.join(30);self.assertEqual(process.exitcode,0)

        finally:

            for process in processes:

                if process.is_alive():process.terminate();process.join(5)

                process.close()

        self.assertEqual(path.read_text(encoding='utf-8'),'120')


    def test_json_exception_releases_lock(self):

        path=Path(TEMP.name)/'invalid.json';core.atomic_json(path,{'ok':True})

        path.write_text('{invalid',encoding='utf-8')

        with self.assertRaises(json.JSONDecodeError):core.read_json(path)

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:

            pool.submit(core.atomic_json,path,{'recovered':True}).result(timeout=5)

        self.assertEqual(core.read_json(path),{'recovered':True})


    def test_sqlite_connection_closes_on_success_and_exception(self):

        # Garder volontairement la référence : le GC ne doit pas assurer close().

        path=Path(TEMP.name)/'explicit-close.db'

        for failing in (False,True):

            try:

                with core.sqlite_connection(path,readonly=False) as connection:

                    connection.execute('CREATE TABLE IF NOT EXISTS fictif(id INTEGER)')

                    if failing:raise RuntimeError('simulated failure')

            except RuntimeError:

                self.assertTrue(failing)

            with self.assertRaises(sqlite3.ProgrammingError):connection.execute('SELECT 1')

            renamed=path.with_suffix('.renamed');path.rename(renamed);renamed.unlink()


    def test_sqlite_readonly_and_transactions(self):

        path=Path(TEMP.name)/'transactions.db'

        with core.sqlite_connection(path,readonly=False) as connection:

            connection.execute('CREATE TABLE fictif(id INTEGER)')

            connection.execute('INSERT INTO fictif VALUES(1)')

        with self.assertRaises(RuntimeError):

            with core.sqlite_connection(path,readonly=False) as connection:

                connection.execute('INSERT INTO fictif VALUES(2)')

                raise RuntimeError('rollback')

        with core.sqlite_connection(path) as connection:

            self.assertEqual(connection.execute('SELECT id FROM fictif').fetchall(),[(1,)])

            with self.assertRaises(sqlite3.OperationalError):connection.execute('DELETE FROM fictif')

        path.unlink()


    def test_application_readers_close_connections(self):

        from unittest.mock import patch

        connections=[];connect=sqlite3.connect

        def track(*args,**kwargs):

            connection=connect(*args,**kwargs);connections.append(connection);return connection

        with patch('jarvis_v45_core.sqlite3.connect',side_effect=track):

            for _ in range(5):

                self.web.read_db();self.pdf.client_info(1)

        self.assertEqual(len(connections),10)

        for connection in connections:

            with self.assertRaises(sqlite3.ProgrammingError):connection.execute('SELECT 1')

        # rename est un vrai contrôle de libération des handles sous Windows.

        renamed=core.DB.with_suffix('.released')

        core.DB.rename(renamed);renamed.rename(core.DB)


    def test_application_readers_close_on_query_error(self):

        from unittest.mock import patch

        path=Path(TEMP.name)/'missing-schema.db'

        with core.sqlite_connection(path,readonly=False):pass

        connections=[];connect=sqlite3.connect

        def track(*args,**kwargs):

            connection=connect(*args,**kwargs);connections.append(connection);return connection

        with patch('jarvis_v45_core.sqlite3.connect',side_effect=track), patch.object(self.web,'DB',path), patch.object(self.pdf,'DB',path):

            with self.assertRaises(sqlite3.OperationalError):self.web.read_db()

            self.assertIsNone(self.pdf.client_info(1))

        for connection in connections:

            with self.assertRaises(sqlite3.ProgrammingError):connection.execute('SELECT 1')

        path.unlink()


    def test_settings_and_analyze(self):

        self.request('/api/settings',{'tarif_horaire_ht':'42,50'})

        result=json.loads(self.request('/api/analyze',{'texte':'Client Fictif main œuvre deux heures'}))

        self.assertEqual(len(result['lignes']),1)

        self.assertEqual(result['lignes'][0]['quantite'],2)

        self.web.SETTINGS.write_text('{broken',encoding='utf-8')

        try:

            with self.assertRaises(urllib.error.HTTPError):self.request('/health')

        finally:self.web.SETTINGS.unlink()


if __name__=='__main__':unittest.main()


