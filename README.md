# JARVIS — version propre v2 (Business v49 adopté)

Assistant personnel façon Iron Man, commencé avec ChatGPT, repris avec Nova.
C'est la version propre v2 : le cœur vocal + HUD de la v1, avec le Business v49
à la place du Business v44.

## Ce que c'est

- **Interface HUD Stark** : fenêtre bleue avec horloge, graphiques et journal de conversation (v37).
- **Voix** : on dit « Jarvis », il écoute, il répond en français (vocal v31, Whisper + Ollama).
- **Business v49** : devis professionnels (v48) puis factures de **démonstration** (v49),
  en local seulement, avec des données fictives. Rien n'est vraiment émis.
- **Concours** : il cherche des jeux-concours et donne des pistes à vérifier (v8 corrigé).
  Il ne participe à rien tout seul.

Tout marche en local, sur ton PC. Aucune clé API en dur dans le code.

## Windows 11 uniquement

Ce projet ne marche que sur Windows 11.
Il utilise la voix Windows, PowerShell, et des chemins Windows.

## Ce qu'il faut avant de lancer

1. **Python 3.12**, avec un environnement virtuel `.venv` dans ce dossier.
2. **Ollama** installé et démarré, avec le modèle `qwen2.5:7b`.
   Pour vérifier : ouvre `http://localhost:11434` dans ton navigateur, ou lance `ollama list` dans un terminal.
3. **LibreHardwareMonitor**, avec son serveur web activé sur le port 8085.
   C'est lui qui donne les températures et les infos du GPU à l'interface.
   Sans lui, Jarvis démarre quand même, mais sans les capteurs GPU.
4. Les bibliothèques Python, à installer dans `.venv` :
   ```
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
   Pour les tests Business seulement :
   ```
   .venv\Scripts\python.exe -m pip install -r requirements-v45-test.txt
   .venv\Scripts\python.exe tests\run_regression.py
   ```
   Résultat vérifié le 10/12/2026 : **92 tests, 92 réussis**.

## Comment lancer

Le plus simple, dans ce dossier :

```
.venv\Scripts\python.exe main.py
```

`main.py` vérifie d'abord le `.venv`, Ollama et LibreHardwareMonitor, il t'explique ce qui manque, puis il lance l'interface v37.
L'interface lance ensuite toute seule le moteur vocal v31.

Tu peux aussi lancer chaque partie à la main, dans ce dossier :
- Interface + voix : `.venv\Scripts\python.exe jarvis-interface-v37-voix.py`
- Voix seule : `.venv\Scripts\python.exe jarvis-vocal-auto-v31-voix.py`
- Business v49 (factures démo) : `.venv\Scripts\python.exe jarvis_v49_mobile.py`
  puis ouvre `http://127.0.0.1:8773/` et saisis la clé affichée dans la console.
  C'est un prototype en HTTP, sur ton PC uniquement, avec des données fictives.
- Business v48 (devis) : `.venv\Scripts\python.exe jarvis-business-v48-mobile.py`
  puis ouvre `http://127.0.0.1:8772/`
- Business desktop : `.venv\Scripts\python.exe jarvis-business-v32.py`
- Concours : `.venv\Scripts\python.exe jarvis-concours-v8-corrige.py`

Pour tester juste la voix avant tout :
```
.venv\Scripts\python.exe test-whisper.py
.venv\Scripts\python.exe test-activation.py
```

## Fichiers gardés

| Fichier | Rôle |
|---|---|
| `main.py` | Lanceur unique, vérifie ce qu'il faut avant de démarrer |
| `jarvis-interface-v37-voix.py` | Interface HUD Stark, la plus récente (v37) |
| `jarvis-vocal-auto-v31-voix.py` | Moteur vocal, le plus récent (v31) : Whisper + Ollama + voix Windows |
| `jarvis_v49_mobile.py` | **Business v49, la référence adoptée** : factures démo, port 8773, `127.0.0.1` seulement |
| `jarvis_v49_factures_demo.py` | Business v49 : registre SQLite des factures fictives, jamais émises |
| `jarvis_v49_pdf_demo.py` | Business v49 : PDF des factures démo |
| `jarvis-business-v48-mobile.py` | Business v48 : devis professionnels, port 8772 |
| `jarvis_v48_pdf.py` | Business v48 : PDF des devis |
| `jarvis-business-v46-mobile.py` | Business v46/v47 : mobile sécurisé + fiches clients, port 8770 |
| `jarvis_v47_clients.py` | Business v47 : créer / consulter / modifier des fiches clients fictives |
| `jarvis-business-v45-mobile.py` | Business v45 : fiabilisation, port 8769 |
| `jarvis-business-v45-pdf.py` | Business v45 : PDF brouillon |
| `jarvis_v45_core.py` | Business v45-v49 : calculs au centime, base SQLite, JSON |
| `jarvis_v45_demo.py`, `jarvis_v45_health.py` | Business v45 : démo et diagnostic |
| `jarvis-business-v32.py` | Business desktop (Tkinter), gardé en option : c'est lui que l'interface v37 lance |
| `jarvis-concours-v8-corrige.py` | Concours v8.1, pistes à valider par un humain |
| `jarvis_modules_v30.py` | Routeur de modules (v30) |
| `test-whisper.py` | Test : micro + Whisper |
| `test-activation.py` | Test : réveil par le mot « Jarvis » |
| `jarvis-test-corrige.py` | Test : détection du mot « Jarvis » |

Dossiers en plus : `docs/` (docs V45 à V49), `examples/v48/` (entreprise, client et devis fictifs),
`tests/` (tests V45 à V49 + `run_regression.py`), `v45.yml` (à mettre dans `.github/workflows/` si tu veux la CI).

## Ce qu'il faut savoir

- **Business v49, c'est de la démo, pas du vrai** : devis et factures avec des numéros `DEMO-`,
  confirmation humaine obligatoire, un devis ne peut pas être converti deux fois,
  aucune facture officielle, aucun envoi, aucun déploiement public.
- **Business v44 est remplacé** : il n'est plus dans cette version propre.
  La chaîne v45 → v49 est en `127.0.0.1` seulement, avec la clé en en-tête `X-Jarvis-Key`,
  au lieu du v44 en `0.0.0.0` avec le jeton dans l'URL.
- **L'interface lance toujours le Business v32 (desktop)**, pas le v49.
  C'est comme ça dans le code d'origine. Le v49 se lance à part, voir plus haut.
- **Le GPU « Radeon RX 9070 » est écrit en dur** dans le vocal v31 et l'interface v37.
  Sur un autre GPU, les infos GPU seront fausses ou absentes. Le reste marche quand même.
- **La mémoire de conversation n'est pas sauvegardée** : 12 messages gardés en mémoire, effacés quand on ferme Jarvis.
- **Le module Trading n'existe pas** : si on le demande à voix haute, Jarvis répond qu'il n'est pas installé.
- **Le routeur `jarvis_modules_v30.py` pointe vers `jarvis-business-v0.py`**, qui n'est pas gardé ici.
  Il dira donc « module introuvable » pour Business tant qu'on ne le met pas à jour vers v32 ou v49.
- **Business v45-v49 est un prototype en HTTP non chiffré** : à utiliser uniquement sur ton PC,
  avec des données fictives. Ne jamais l'exposer sur internet, ne jamais y mettre de vrais clients.
- **Les données ne sont pas dans ce dossier** : les bases SQLite et les PDF se créent au premier lancement, vides.
  Elles sont exclues de GitHub par le `.gitignore`.
- **Concours v9 et Hub v1 ne sont pas dans cette version** : le Concours v9 et le Hub
  (fenêtre centrale Business + Content + Concours) restent à intégrer ensuite, si tu veux.

Voir `TRIAGE-v2.md` pour la liste complète : ce qui a été gardé, ce qui a changé par rapport à la v1,
et ce qui ne doit pas aller sur GitHub.
