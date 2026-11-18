"""Lance les régressions sans laisser des workers HTTP daemonisés tenir SQLite ouvert.

Sur Windows, ThreadingHTTPServer.server_close() doit attendre la fin des handlers
avant le nettoyage des répertoires temporaires utilisés par les tests V45–V48.
Ce réglage ne modifie aucun serveur de production.
"""
from pathlib import Path
import http.server
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# server_close() attend maintenant les threads de requête avant le cleanup.
http.server.ThreadingHTTPServer.daemon_threads = False
http.server.ThreadingHTTPServer.block_on_close = True


def main():
    suite = unittest.defaultTestLoader.discover(
        start_dir=str(ROOT / "tests"),
        pattern="test*.py",
        top_level_dir=str(ROOT / "tests"),
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
