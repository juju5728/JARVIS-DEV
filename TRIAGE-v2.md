# Tri Jarvis — version propre v2 (Business v49) du 10/12/2026

Source : version propre v1 + branches Business du repo public
`github.com/juju5728/JARVIS-DEV` (dev/business-v45 à v49), lues le 10/12/2026.
Les originaux n'ont pas été touchés. Seules des copies des fichiers gardés sont dans ce dossier.

## Ce qui change par rapport à la v1

- **Business v44 retiré**, remplacé par la chaîne **v45 → v49**.
- **Business v38 (dictée) et v39 (PDF) retirés** : remplacés par `jarvis_v45_core.py`,
  `jarvis_v48_pdf.py` et `jarvis_v49_pdf_demo.py`.
- **Cœur gardé tel quel** : interface v37, vocal v31, Business v32 desktop,
  concours v8 corrigé, routeur v30, 3 tests.
- **Ajoutés** : docs V45-V49, exemples fictifs v48, tests V45-V49, `v45.yml` (CI).

## Fichiers gardés — 20 fichiers `.py` (hors `main.py`)

| Fichier | Source | Raison |
|---|---|---|
| `jarvis-interface-v37-voix.py` | v1, inchangé | Interface HUD la plus récente (v37) |
| `jarvis-vocal-auto-v31-voix.py` | v1, inchangé | Moteur vocal le plus récent (v31) |
| `jarvis-business-v32.py` | v1, inchangé | Business desktop, c'est lui que l'interface v37 lance |
| `jarvis_v49_mobile.py` | branche v49 | **Business v49, référence adoptée** : factures démo, port 8773 |
| `jarvis_v49_factures_demo.py` | branche v49 | Registre SQLite des factures fictives, jamais émises |
| `jarvis_v49_pdf_demo.py` | branche v49 | PDF des factures démo |
| `jarvis-business-v48-mobile.py` | branche v48 | Devis professionnels, port 8772 |
| `jarvis_v48_pdf.py` | branche v48 | PDF des devis |
| `jarvis-business-v46-mobile.py` | branche v47 | Mobile sécurisé + fiches clients, port 8770 |
| `jarvis_v47_clients.py` | branche v48 | Fiches clients fictives (créer / consulter / modifier) |
| `jarvis-business-v45-mobile.py` | branche v45 | Fiabilisation, port 8769 |
| `jarvis-business-v45-pdf.py` | branche v45 | PDF brouillon v45 |
| `jarvis_v45_core.py` | branche v45 | Calculs au centime, base SQLite, JSON |
| `jarvis_v45_demo.py` | branche v45 | Démo v45 |
| `jarvis_v45_health.py` | branche v45 | Diagnostic v45 |
| `jarvis-concours-v8-corrige.py` | v1, inchangé | Concours v8.1 |
| `jarvis_modules_v30.py` | v1, inchangé | Routeur de modules (pointe toujours vers Business v0, non gardé) |
| `test-whisper.py`, `test-activation.py`, `jarvis-test-corrige.py` | v1, inchangés | Tests voix / réveil |

Fichiers créés ici : `README.md`, `requirements.txt`, `main.py`, `.gitignore` (repris de la v1), `TRIAGE-v2.md`.
Fichiers repris : `requirements-v45.txt`, `requirements-v45-test.txt`, `v45.yml`, `docs/`, `examples/v48/`, `tests/`.

## Ce qui manquait et a été récupéré

En préparant la v2, trois fichiers Business manquaient dans la première copie,
et les tests échouaient à cause d'eux. Ils ont été récupérés du repo public, en lecture seule,
sans rien exécuter sur le repo :
- `jarvis_v47_clients.py` — branche `dev/business-v48-devis-professionnels`
- `jarvis-business-v45-mobile.py` et `jarvis-business-v45-pdf.py` — branche `dev/business-v45-fiabilisation`
- `jarvis-business-v46-mobile.py` — d'abord récupéré de la branche v46, puis remplacé par
  la version de la branche `dev/business-v47-fiches-clients`, qui contient les fiches clients
  (« Mes clients », `/api/client/create`). Sans elle, 2 tests échouaient.

## Vérification faite le 10/12/2026

- `python -m py_compile` sur tous les fichiers `.py` du dossier et des tests : OK.
- Tests Business : `python tests/run_regression.py` → **92 tests, 92 réussis (OK)**.
  C'est le chiffre annoncé dans les docs V49 (55 de régression V45-V48 + 37 nouvelles).
- Aucune clé API, aucun mot de passe, aucun secret en dur vu dans les fichiers lus.
- Exécution réelle non faite ici (Windows 11 uniquement, pas d'Ollama ni de LibreHardwareMonitor
  sur cette machine). Les tests Business, eux, ont bien tourné ici.

## Réserve honnête sur la fidélité des copies

Les fichiers Business ont été récupérés du repo public par lecture du texte affiché
(`browser.open` sur les URLs raw GitHub), pas par copie d'octets avec git.
`py_compile` passe partout et les 92 tests passent, mais l'identité octet pour octet
ne peut pas être prouvée à partir d'un rendu texte seul. Avant de considérer cette
v2 comme définitive, une comparaison d'empreinte (hash) avec le dépôt, côté PC
avec git, est recommandée. Points précis à vérifier en priorité :
- `jarvis_v49_mobile.py` (778 lignes) : 2 lignes étaient masquées (`<redacted>`) dans
  l'affichage et ont été reconstruites d'après le contexte du code
  (signature de `create_server` et affectation du jeton de session).
- `jarvis-business-v48-mobile.py` (866 lignes) : l'affichage en comptait 874,
  car il coupe les très longues lignes ; elles ont été recollées, `py_compile` passe,
  mais la fidélité caractère par caractère du HTML/JS sur ces lignes reste à confirmer.
- `tests/test_v49_mobile.py` : la ligne 44 (argument du jeton) était masquée dans
  l'affichage et a été reconstruite comme `token=self.token`, cohérent avec le reste
  du fichier.
- Docs : l'affichage insérait des lignes vides et coupait les longues lignes ;
  elles ont été neutralisées et relues ligne par ligne.

## Ce qui n'est pas dans cette version

- **Concours v9** (`jarvis_concours_v9.py`, 19 tests) : plus récent que le v8 gardé ici,
  à intégrer ensuite si Julien veut.
- **Hub v1** (`jarvis-hub-v1.py`) : fenêtre centrale Business + Content + Concours,
  lance le Business v49 mais pas le vocal ni le HUD. Pas encore de lanceur unique
  HUD + vocal + Business v49 + Concours v9.
- **Business v50** : aucun fichier trouvé le 10/12/2026, ne pas s'y fier.
- **Content / vidéos** : `jarvis-content/`, wombat, Tour Eiffel — exclus de GitHub, comme en v1.

## Exclu de GitHub — ne jamais commiter

Comme en v1 : `.venv/`, `__pycache__/`, `*.pyc`, `*.zip`, `jarvis-business-data/`,
`jarvis-concours-data/`, `*.db`, `*.sqlite3`, `*.pdf`, `.env`, `imv_wombat_package/`,
`jarvis-content/`, `*.mp4`, `*.mp3`, `*.png`, etc. Voir le `.gitignore` du dossier.

Les données Business v49 se créent dans `jarvis-business-data/v49-demo-ui/` au premier lancement.
