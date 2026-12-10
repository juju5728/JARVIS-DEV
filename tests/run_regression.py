"""Lance les régressions avec fermeture déterministe des ressources de test.


Le serveur HTTP de V48 utilise des workers daemonisés par défaut. Le fixture

SQLite de WebTests utilise aussi le context manager natif sqlite3, qui ne ferme

pas la connexion. Ces ajustements sont limités au runner de tests : aucun serveur

ou module métier V45–V48 n'est modifié.

"""

from pathlib import Path

import http.server

import sqlite3

import sys

import unittest


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "tests"))


# server_close() attend les threads de requête avant le nettoyage temporaire.

http.server.ThreadingHTTPServer.daemon_threads = False

http.server.ThreadingHTTPServer.block_on_close = True



def _fermer_connexion_fixture_v48():

    """Force la fermeture de la connexion ouverte dans WebTests.setUpClass."""

    import test_v48


    original_setup = test_v48.WebTests.setUpClass.__func__

    original_connect = sqlite3.connect


    class ClosingConnection:

        def __init__(self, *args, **kwargs):

            self.connection = original_connect(*args, **kwargs)


        def __enter__(self):

            return self.connection.__enter__()


        def __exit__(self, *exc_info):

            try:

                return self.connection.__exit__(*exc_info)

            finally:

                self.connection.close()


    def setup(cls):

        sqlite3.connect = lambda *args, **kwargs: ClosingConnection(*args, **kwargs)

        try:

            original_setup(cls)

        finally:

            sqlite3.connect = original_connect


    test_v48.WebTests.setUpClass = classmethod(setup)



def main():

    # Discover d'abord : test_v45 fixe JARVIS_V45_DATA_DIR avant d'importer core.

    suite = unittest.defaultTestLoader.discover(

        start_dir=str(ROOT / "tests"),

        pattern="test*.py",

        top_level_dir=str(ROOT / "tests"),

    )

    _fermer_connexion_fixture_v48()

    result = unittest.TextTestRunner(verbosity=2).run(suite)

    raise SystemExit(0 if result.wasSuccessful() else 1)



if __name__ == "__main__":

    main()


