"""Contrôle hors HTTP, sans écriture ni identifiant requis."""

import importlib.util

from pathlib import Path

import sys



def main():

    try:

        import reportlab

        spec=importlib.util.spec_from_file_location('v45health',Path(__file__).with_name('jarvis-business-v45-mobile.py'))

        app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app)

        app.read_db();app.load_settings()

        print('OK V45 : schéma SQLite lisible, paramètres valides, ReportLab disponible')

        return 0

    except Exception as exc:

        print('ÉCHEC V45 : '+str(exc),file=sys.stderr)

        return 1


if __name__=='__main__':sys.exit(main())
