"""V46 security regression tests, strictly loopback with synthetic data."""

import importlib.util

import json

from pathlib import Path

import sqlite3

from contextlib import closing

import shutil

import subprocess

import tempfile

import threading

import unittest

import urllib.error

import urllib.request


ROOT = Path(__file__).resolve().parents[1]



def load_v46():

    spec = importlib.util.spec_from_file_location("jarvis_v46_web", ROOT / "jarvis-business-v46-mobile.py")

    mod = importlib.util.module_from_spec(spec)

    spec.loader.exec_module(mod)

    return mod



class V46LocalSecurityTests(unittest.TestCase):

    @classmethod

    def setUpClass(cls):

        cls.tmp = tempfile.TemporaryDirectory(prefix="jarvis-v46-security-")

        cls.web = load_v46()

        base = Path(cls.tmp.name)

        cls.web.DB = base / "business.db"

        cls.web.DRAFTS = base / "brouillons-v46"

        cls.web.PDFS = base / "pdf-v46"

        cls.web.SETTINGS = base / "parametres-v46.json"

        with closing(sqlite3.connect(cls.web.DB)) as db:

            db.executescript(

                "CREATE TABLE clients(id INTEGER PRIMARY KEY, nom TEXT, telephone TEXT, adresse TEXT);"

                "CREATE TABLE catalogue(id INTEGER PRIMARY KEY, designation TEXT, unite TEXT, prix_centimes INTEGER, actif INTEGER);"

                "INSERT INTO clients VALUES(1,'Client Fictif V46','','Adresse fictive');"

                "INSERT INTO catalogue VALUES(1,'Mitigeur fictif','unité',1200,1);"

            )

        cls.server = cls.web.ThreadingHTTPServer(("127.0.0.1", 0), cls.web.Handler)

        cls.server.daemon_threads = False

        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)

        cls.thread.start()

        cls.url = f"http://127.0.0.1:{cls.server.server_port}"

        cls.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


    @classmethod

    def tearDownClass(cls):

        cls.server.shutdown()

        cls.server.server_close()

        cls.thread.join(timeout=5)

        cls.tmp.cleanup()


    def request(self, path, *, key=False, data=None, headers=None):

        h = dict(headers or {})

        if key:

            h["X-Jarvis-Key"] = self.web.TOKEN

        if data is not None:

            h["Content-Type"] = "application/json"

        req = urllib.request.Request(

            self.url + path,

            data=json.dumps(data).encode("utf-8") if data is not None else None,

            headers=h,

        )

        return self.http.open(req, timeout=5)


    def assert_forbidden(self, path, **kwargs):

        with self.assertRaises(urllib.error.HTTPError) as ctx:

            self.request(path, **kwargs)

        self.assertEqual(ctx.exception.code, 403)

        ctx.exception.close()


    def test_home_has_no_embedded_secret_or_url_key(self):

        with self.request("/") as response:

            html = response.read().decode("utf-8")

            self.assertEqual(response.status, 200)

            self.assertEqual(response.headers["Cache-Control"], "no-store")

            self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")

            self.assertEqual(response.headers["X-Frame-Options"], "DENY")

            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])

        self.assertNotIn(self.web.TOKEN, html)

        self.assertNotIn("__TOKEN__", html)

        self.assertNotIn("?key=", html)

        self.assertIn("id=\"accessKey\"", html)

        self.assertIn("id=\"workspace\" hidden", html)

        self.assertIn("URL.createObjectURL", html)

        self.assertIn("X-Jarvis-Key", html)

        self.assertNotIn("init();render();", html)


    def test_embedded_javascript_parses_when_node_available(self):

        node = shutil.which("node")

        if not node:

            self.skipTest("Node.js unavailable on this runner")

        script = self.web.HTML.split("<script>", 1)[1].split("</script>", 1)[0]

        result = subprocess.run(

            [node, "--check"], input=script, capture_output=True,

            text=True, timeout=10, check=False,

        )

        self.assertEqual(result.returncode, 0, result.stderr)


    def test_query_key_is_not_authorization(self):

        self.assert_forbidden("/health")

        self.assert_forbidden("/health?key=" + self.web.TOKEN)

        self.assert_forbidden("/api/data?key=" + self.web.TOKEN)

        with self.request("/health", key=True) as response:

            self.assertEqual(json.load(response)["version"], 46)

        with self.request("/api/data", key=True) as response:

            data = json.load(response)

            self.assertEqual(data["clients"][0]["nom"], "Client Fictif V46")


    def test_host_header_blocks_rebinding(self):

        self.assert_forbidden("/", headers={"Host": "malicious.example"})

        self.assert_forbidden("/health", key=True, headers={"Host": "malicious.example"})

        self.assert_forbidden("/api/data", key=True, headers={"Host": "127.0.0.1:9999"})


    def test_missing_client_reports_friendly_error(self):

        payload = {

            "client_id": "",

            "lignes": [{"designation": "Essai", "unite": "unité", "quantite": "1", "prix_ht": "10"}],

            "tva": "20",

        }

        with self.assertRaises(urllib.error.HTTPError) as ctx:

            self.request("/api/preview", key=True, data=payload)

        with ctx.exception as response:

            self.assertEqual(response.code, 400)

            self.assertIn("Choisis un client existant", json.load(response)["error"])

        with self.assertRaises(ValueError) as ctx:

            self.web.validate(payload)

        self.assertIn("Choisis un client existant", str(ctx.exception))


    def test_saved_hourly_rate_has_priority_and_catalogue_remains_available(self):

        clients = [{"id": 1, "nom": "Client Fictif V46"}]

        catalogue = [{

            "id": 1, "designation": "Main-d’œuvre plomberie",

            "unite": "heure", "prix_ht_centimes": 4250,

        }]

        self.web.save_settings({"tarif_horaire_ht": "55"})

        result = self.web.analyze("deux heures de main d’œuvre", clients, catalogue)

        line = result["lignes"][0]

        self.assertEqual(line["prix_ht_centimes"], 5500)

        self.assertEqual(line["prix_catalogue_centimes"], 4250)

        self.assertEqual(line["quantite"], 2)

        self.assertIn("useCatalogueRate", self.web.HTML)

        self.assertIn("Utiliser le tarif catalogue", self.web.HTML)


    def test_catalogue_is_fallback_when_no_global_hourly_rate(self):

        clients = [{"id": 1, "nom": "Client Fictif V46"}]

        catalogue = [{

            "id": 1, "designation": "Main-d’œuvre plomberie",

            "unite": "heure", "prix_ht_centimes": 4250,

        }]

        self.web.save_settings({"tarif_horaire_ht": ""})

        line = self.web.analyze("deux heures de main d’œuvre", clients, catalogue)["lignes"][0]

        self.assertEqual(line["prix_ht_centimes"], 4250)

        self.assertEqual(line["prix_catalogue_centimes"], 4250)


    def test_saved_hourly_rate_works_without_catalogue_line(self):

        self.web.save_settings({"tarif_horaire_ht": "55"})

        line = self.web.analyze("deux heures de main d’œuvre", [], [])["lignes"][0]

        self.assertEqual(line["prix_ht_centimes"], 5500)

        self.assertNotIn("prix_catalogue_centimes", line)


    def test_v47_client_page_is_auth_protected(self):

        with self.request("/") as response:

            html = response.read().decode("utf-8")

            self.assertIn("Mes clients", html)

            self.assertIn("showClientDetails", html)

        self.assert_forbidden("/api/client/1")

        with self.request("/api/client/1", key=True) as response:

            item = json.load(response)

            self.assertEqual(item["nom"], "Client Fictif V46")

            self.assertEqual(item["historique"], [])

        with self.assertRaises(urllib.error.HTTPError) as ctx:

            self.request("/api/client/999", key=True)

        ctx.exception.close()

        self.assertEqual(ctx.exception.code, 400)


    def test_v47_edit_endpoint_requires_auth_and_prevents_stale_overwrite(self):

        create = {"nom": "Client fictif édition", "telephone": "0000000000",

                  "adresse": "Adresse fictive"}

        self.assert_forbidden("/api/client/create", data=create)

        with self.request("/api/client/create", key=True, data=create) as response:

            client_id = json.load(response)["id"]

        with self.request(f"/api/client/{client_id}", key=True) as response:

            original = json.load(response)

        expected = {key: original[key] for key in ("nom", "telephone", "adresse")}

        payload = {"id": client_id, "nom": "Client fictif corrigé",

                   "telephone": "0123456789", "adresse": "Nouvelle adresse fictive",

                   "attendu": expected}

        self.assert_forbidden("/api/client/update", data=payload)

        with self.assertRaises(urllib.error.HTTPError) as ctx:

            self.request("/api/client/update", key=True,

                         data={key: value for key, value in payload.items()

                               if key != "attendu"})

        ctx.exception.close()

        self.assertEqual(ctx.exception.code, 400)

        with self.request("/api/client/update", key=True, data=payload) as response:

            self.assertTrue(json.load(response)["ok"])

        with self.request(f"/api/client/{client_id}", key=True) as response:

            updated = json.load(response)

        self.assertEqual(updated["nom"], "Client fictif corrigé")

        self.assertEqual(updated["telephone"], "0123456789")

        self.assertEqual(updated["adresse"], "Nouvelle adresse fictive")

        self.assertEqual(updated["id"], client_id)

        with self.assertRaises(urllib.error.HTTPError) as ctx:

            self.request("/api/client/update", key=True, data=payload)

        with ctx.exception as response:

            self.assertEqual(response.code, 400)

            self.assertIn("recharge la fiche", json.load(response)["error"])

        with self.request(f"/api/client/{client_id}", key=True) as response:

            self.assertEqual(json.load(response)["nom"], "Client fictif corrigé")


    def test_preview_requires_header(self):

        payload = {

            "client_id": 1,

            "lignes": [{"designation": "Essai", "unite": "unité", "quantite": "1", "prix_ht": "10"}],

            "tva": "20",

        }

        self.assert_forbidden("/api/preview", data=payload)

        with self.request("/api/preview", key=True, data=payload) as response:

            self.assertEqual(json.load(response)["ttc"], 1200)


    def test_pdf_download_requires_header_and_has_no_store(self):

        self.web.PDFS.mkdir(parents=True, exist_ok=True)

        name = "brouillon-20261031-010203-abcdef12-BROUILLON.pdf"

        fake_pdf = b"%PDF-1.4\\nsynthetic-test-only"

        (self.web.PDFS / name).write_bytes(fake_pdf)

        self.assert_forbidden("/download/" + name + "?key=" + self.web.TOKEN)

        with self.request("/download/" + name, key=True) as response:

            self.assertEqual(response.read(), fake_pdf)

            self.assertEqual(response.headers["Cache-Control"], "no-store")

            self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")

            self.assertEqual(response.headers["X-Frame-Options"], "DENY")

            self.assertIn("attachment", response.headers["Content-Disposition"])



if __name__ == "__main__":

    unittest.main()


