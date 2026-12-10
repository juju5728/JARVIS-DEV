"""Tests HTTP de l'interface V49 avec exemples fictifs et registre temporaire."""

import hashlib

import json

import re

from pathlib import Path

import sqlite3

from contextlib import closing

import tempfile

import threading

import unittest

from urllib.error import HTTPError

from urllib.request import Request, urlopen


import jarvis_v49_mobile as mobile



class V49MobileTests(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory(prefix="jarvis-v49-ui-")

        self.addCleanup(self.temp.cleanup)

        self.data_dir = Path(self.temp.name) / "v49-demo-ui"

        self.token = "test-session-key-for-v49-local-ui"

        self.server = mobile.create_server(

            host="127.0.0.1", port=0, data_dir=self.data_dir, token=self.token,

        )

        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

        self.thread.start()

        self.addCleanup(self._stop_server)

        self.base = "http://127.0.0.1:" + str(self.server.server_port)


    def _stop_server(self):

        if self.thread.is_alive():

            self.server.shutdown()

            self.thread.join(timeout=3)

        self.server.server_close()


    def request(self, path, *, method="GET", payload=None, auth=True, host=None):

        headers = {"Host": host or ("127.0.0.1:" + str(self.server.server_port))}

        if auth:

            headers["X-Jarvis-Key"] = self.token

        data = None

        if payload is not None:

            headers["Content-Type"] = "application/json"

            data = json.dumps(payload).encode("utf-8")

        request = Request(self.base + path, data=data, headers=headers, method=method)

        try:

            with urlopen(request, timeout=4) as response:

                return response.status, response.headers, response.read()

        except HTTPError as exc:

            return exc.code, exc.headers, exc.read()


    def create_invoice(self):

        status, _, body = self.request(

            "/api/invoice/create", method="POST", payload={"confirmation": True},

        )

        self.assertEqual(status, 201, body.decode("utf-8"))

        return json.loads(body)["numero"]


    def test_api_requires_header_token_and_rejects_query_token(self):

        status, _, _ = self.request("/api/state", auth=False)

        self.assertEqual(status, 403)

        status, _, _ = self.request("/api/state?token=" + self.token, auth=False)

        self.assertEqual(status, 403)


    def test_host_header_is_restricted_to_loopback(self):

        status, _, _ = self.request("/api/state", host="attacker.example")

        self.assertEqual(status, 403)


    def test_state_uses_only_fictional_example_without_creating_database(self):

        sample_hashes = {

            name: hashlib.sha256((mobile.EXAMPLES / name).read_bytes()).hexdigest()

            for name in ("devis-brouillon.json", "client-fictif.json", "entreprise-fictive.json")

        }

        status, _, body = self.request("/api/state")

        self.assertEqual(status, 200)

        state = json.loads(body)

        self.assertEqual(state["devis"]["reference"], "DEMO-V48-001")

        self.assertIn("Fictif", state["devis"]["client"])

        self.assertEqual(state["historique"], [])

        self.assertFalse(self.data_dir.exists())

        for name, digest in sample_hashes.items():

            self.assertEqual(hashlib.sha256((mobile.EXAMPLES / name).read_bytes()).hexdigest(), digest)


    def test_creation_requires_explicit_human_confirmation(self):

        status, _, _ = self.request(

            "/api/invoice/create", method="POST", payload={"confirmation": False},

        )

        self.assertEqual(status, 400)

        self.assertFalse(self.data_dir.exists())


    def test_create_history_and_pdf_are_isolated_and_in_memory(self):

        number = self.create_invoice()

        self.assertRegex(number, r"^DEMO-FAC-20\d{2}-000001$")

        status, _, body = self.request("/api/state")

        self.assertEqual(status, 200)

        self.assertEqual(json.loads(body)["historique"][0]["numero"], number)

        status, headers, pdf = self.request("/api/invoice/" + number + "/pdf")

        self.assertEqual(status, 200)

        self.assertEqual(headers.get_content_type(), "application/pdf")

        self.assertTrue(pdf.startswith(b"%PDF"))

        files = list(self.data_dir.iterdir())

        self.assertEqual([item.name for item in files], [mobile.DATABASE_NAME])

        self.assertFalse(any(item.suffix.lower() == ".pdf" for item in files))


    def test_payment_requires_confirmation_and_cannot_exceed_balance(self):

        number = self.create_invoice()

        status, _, _ = self.request(

            "/api/payment", method="POST",

            payload={"numero": number, "montant_centimes": 10000, "confirmation": False},

        )

        self.assertEqual(status, 400)

        status, _, _ = self.request(

            "/api/payment", method="POST",

            payload={"numero": number, "montant_centimes": 999999, "confirmation": True},

        )

        self.assertEqual(status, 400)

        status, _, _ = self.request(

            "/api/payment", method="POST",

            payload={"numero": number, "montant_centimes": 10000, "confirmation": True},

        )

        self.assertEqual(status, 201)

        status, _, body = self.request("/api/invoice/" + number)

        self.assertEqual(status, 200)

        invoice = json.loads(body)

        self.assertEqual(invoice["solde_fictif_centimes"], 12464)

        self.assertEqual(invoice["statut_paiement_demo"], "PARTIEL_FICTIF")


    def test_credit_note_is_only_a_read_only_preview(self):

        number = self.create_invoice()

        status, _, before = self.request("/api/invoice/" + number)

        self.assertEqual(status, 200)

        status, _, preview = self.request(

            "/api/credit-note", method="POST",

            payload={"numero": number, "confirmation": True},

        )

        self.assertEqual(status, 200)

        result = json.loads(preview)

        self.assertEqual(result["etat"], "A_ETUDIER_MANUELLEMENT")

        self.assertEqual(result["mention"], "AUCUN AVOIR ÉMIS")

        status, _, after = self.request("/api/invoice/" + number)

        self.assertEqual(status, 200)

        self.assertEqual(json.loads(after), json.loads(before))

        with closing(sqlite3.connect(self.data_dir / mobile.DATABASE_NAME)) as db:

            self.assertEqual(db.execute("SELECT COUNT(*) FROM factures_demo").fetchone()[0], 1)


    def test_existing_foreign_registry_is_preserved(self):

        self.data_dir.mkdir()

        database = self.data_dir / mobile.DATABASE_NAME

        with closing(sqlite3.connect(database)) as db:

            with db:

                db.execute("CREATE TABLE keep_me (value TEXT)")

                db.execute("INSERT INTO keep_me VALUES ('preserve')")

        before = database.read_bytes()

        status, _, _ = self.request("/api/state")

        self.assertEqual(status, 400)

        self.assertEqual(database.read_bytes(), before)


    def test_non_fictional_example_is_refused(self):

        with tempfile.TemporaryDirectory(prefix="jarvis-v49-examples-") as folder:

            sample = Path(folder)

            for name in ("devis-brouillon.json", "client-fictif.json", "entreprise-fictive.json"):

                (sample / name).write_bytes((mobile.EXAMPLES / name).read_bytes())

            client_path = sample / "client-fictif.json"

            client = json.loads(client_path.read_text(encoding="utf-8"))

            client["nom"] = "Client réel"

            client_path.write_text(json.dumps(client), encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "explicitement fictif"):

                mobile.charger_exemples_fictifs(sample)


    def test_no_send_route_and_no_external_web_resources(self):

        status, _, page = self.request("/", auth=False)

        self.assertEqual(status, 200)

        html = page.decode("utf-8")

        self.assertIn("AUCUN ENVOI", html)

        self.assertNotIn("https://", html)

        self.assertNotIn("mailto:", html)

        self.assertNotIn("<script src=", html)

        status, _, _ = self.request(

            "/api/send", method="POST", payload={"email": "nobody@example.invalid"},

        )

        self.assertEqual(status, 404)



    def test_page_uses_unique_csp_nonces_without_unsafe_inline(self):

        nonces = []

        for _ in range(2):

            status, headers, body = self.request("/", auth=False)

            self.assertEqual(status, 200)

            policy = headers.get("Content-Security-Policy", "")

            script = re.search(r"script-src 'nonce-([^']+)'", policy)

            style = re.search(r"style-src 'nonce-([^']+)'", policy)

            self.assertIsNotNone(script)

            self.assertIsNotNone(style)

            nonce = script.group(1)

            self.assertEqual(style.group(1), nonce)

            self.assertNotIn("unsafe-inline", policy)

            self.assertIn("default-src 'none'", policy)

            self.assertEqual(body.count(('nonce="' + nonce + '"').encode("ascii")), 2)

            nonces.append(nonce)

        self.assertNotEqual(nonces[0], nonces[1])


        status, headers, _ = self.request("/api/state")

        self.assertEqual(status, 200)

        api_policy = headers.get("Content-Security-Policy", "")

        self.assertEqual(

            api_policy,

            "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; object-src 'none'",

        )


    def test_example_loader_rejects_symlinked_ancestor(self):

        with tempfile.TemporaryDirectory(prefix="jarvis-v49-sample-link-") as folder:

            root = Path(folder)

            real = root / "real"

            sample = real / "examples"

            sample.mkdir(parents=True)

            for name in ("devis-brouillon.json", "client-fictif.json", "entreprise-fictive.json"):

                (sample / name).write_bytes((mobile.EXAMPLES / name).read_bytes())

            alias = root / "alias"

            try:

                alias.symlink_to(real, target_is_directory=True)

            except (OSError, NotImplementedError):

                self.skipTest("Liens symboliques de dossier indisponibles dans cet environnement")

            with self.assertRaisesRegex(ValueError, "lien symbolique"):

                mobile.charger_exemples_fictifs(alias / "examples")


    def test_data_directory_rejects_parent_segments(self):

        unsafe = Path(self.temp.name) / "absent" / ".." / "v49-demo-ui"

        with self.assertRaisesRegex(ValueError, r"segments '\.\.'"):

            mobile._data_directory(unsafe, create=True)

        self.assertFalse((Path(self.temp.name) / "v49-demo-ui").exists())


    def test_data_directory_must_be_the_dedicated_ui_folder(self):

        wrong = Path(self.temp.name) / "business-data"

        with self.assertRaisesRegex(ValueError, "v49-demo-ui"):

            mobile._data_directory(wrong, create=True)

        self.assertFalse(wrong.exists())



    def test_security_headers_are_present_on_page_api_and_pdf(self):

        expected = {

            "Cross-Origin-Opener-Policy": "same-origin",

            "Cross-Origin-Resource-Policy": "same-origin",

            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",

        }

        status, headers, _ = self.request("/", auth=False)

        self.assertEqual(status, 200)

        for name, value in expected.items():

            self.assertEqual(headers.get(name), value)


        status, headers, _ = self.request("/api/state")

        self.assertEqual(status, 200)

        for name, value in expected.items():

            self.assertEqual(headers.get(name), value)


        number = self.create_invoice()

        status, headers, body = self.request("/api/invoice/" + number + "/pdf")

        self.assertEqual(status, 200)

        self.assertTrue(body.startswith(b"%PDF"))

        self.assertEqual(headers.get("Content-Disposition"),

                         'attachment; filename="' + number + '-DEMONSTRATION-NON-EMISE.pdf"')

        for name, value in expected.items():

            self.assertEqual(headers.get(name), value)



if __name__ == "__main__":

    unittest.main()


