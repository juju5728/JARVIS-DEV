# JARVIS Business V48 — Devis professionnels de démonstration

## Branche et base vérifiées

Travail uniquement sur `dev/business-v48-devis-professionnels`, départ `6e7b3dfa11ff32dc55c36fe66482a1f86f0a2a32`. La copie initiale était sur `work` : récupération et bascule sur V48 avant toute modification.

V48 ne contenait pas V45–V47. Les 18 fichiers de base ajoutés proviennent exactement du commit V47 `b1739ae6196df682270c188e43e8024eee7d3180`. Comparaison octet par octet effectuée : modules V45/V46, fiches V47, tests, dépendances, documentation et workflow. Aucun fichier applicatif antérieur remplacé. `.gitignore` conserve les règles de V48 et ajoute la protection des dossiers de démonstration et de travail. Aucune fusion, aucun déploiement, aucun accès distant.

## Fonctionnement

- Nouveau lanceur `jarvis-business-v48-mobile.py`, interface française sur `127.0.0.1:8772`. Clé saisie manuellement, transmise dans `X-Jarvis-Key` ; aucun secret dans l’URL ou dans le stockage navigateur. Contrôle Host et protections HTTP repris de V46.
- Nouveau moteur `jarvis_v48_pdf.py` : PDF A4 bleu foncé, blanc et turquoise, emplacement logo facultatif, coordonnées entreprise, client, référence interne, date de création, validité de 1 à 365 jours, prestations, totaux, conditions, observations et zone de signature de démonstration. Aucun chargement de logo ni de ressource distante.
- Coordonnées entreprise vides par défaut, modifiables dans l’interface puis mémorisées explicitement. SIRET : contrôle de format uniquement, pas de vérification administrative. Mentions TVA libres à vérifier. Utiliser des coordonnées fictives ; les coordonnées réelles nécessitent une validation préalable.
- Nouveaux fichiers : `entreprise-v48.json`, `parametres-v48.json`, `brouillons-v48/`, `pdf-v48/` dans le répertoire configuré. Pas de repli sur `jarvis-business-data/`, pas de migration automatique, aucun changement des JSON historiques.
- Chaque nouveau brouillon fige les paramètres entreprise et les coordonnées client. Les modifications ultérieures ne changent pas son PDF. Les totaux persistés sont ignorés à l’export et recalculés. La référence reste interne, sans numérotation officielle.
- Arrondi du prix unitaire au centime, puis arrondi de chaque ligne en centimes, somme HT, TVA arrondie sur le HT et TTC = HT + TVA. `ROUND_HALF_UP`, taux de simulation 0, 5,5, 10 et 20 %. Quantité positive, six décimales maximum, au plus 100000 ; prix au plus 10000000 € HT ; entre 1 et 40 lignes. Exemple : PU 1,005 € → 1,01 € ; × 1,5 = 1,52 € HT ; TVA 5,5 % = 0,08 € ; TTC 1,60 €.
- PDF généré en mémoire puis remplacement atomique du seul PDF cible. Un échec de validation ou de publication conserve le PDF précédent. L’export ne réécrit ni le brouillon ni la base client.
- Uniquement `BROUILLON_NON_EMIS` et `Devis brouillon` ; pas de route d’émission officielle. Les factures préparatoires restent accessibles dans V45/V46. Aucune signature électronique ou acceptation contractuelle, aucun envoi automatique.
- Les fiches clients V47 restent disponibles. Leur création ou modification exige une action explicite dans l’interface ; ne pas effectuer ces actions sur une base de démonstration à préserver. L’historique affiché par V48 concerne ses brouillons V48. Les historiques V45/V46 restent dans leurs interfaces d’origine.

## Windows 11 — essai sans toucher aux données existantes

Python 3.12 et Git, terminal PowerShell à la racine du dépôt. Après récupération des changements revus, vérifier impérativement la branche et l’état du dépôt :

```powershell
git switch dev/business-v48-devis-professionnels
git branch --show-current
git status --short
py -3.12 -m venv .venv-v48
.\.venv-v48\Scripts\python.exe -m pip install -r requirements-v45-test.txt
.\.venv-v48\Scripts\python.exe -m unittest discover -s tests -v
```

Pour visualiser le nouveau modèle immédiatement, sans serveur ni base SQLite :

```powershell
.\.venv-v48\Scripts\python.exe jarvis_v48_pdf.py examples/v48/devis-brouillon.json --entreprise examples/v48/entreprise-fictive.json --client examples/v48/client-fictif.json --sortie "$env:TEMP\JARVIS-V48-DEMO-BROUILLON.pdf"
Start-Process "$env:TEMP\JARVIS-V48-DEMO-BROUILLON.pdf"
```

Pour tester l’interface dans un **nouveau dossier temporaire isolé** :

```powershell
$env:JARVIS_V45_DATA_DIR = Join-Path $env:TEMP ("jarvis-v48-demo-" + [guid]::NewGuid().ToString())
.\.venv-v48\Scripts\python.exe jarvis_v45_demo.py
.\.venv-v48\Scripts\python.exe jarvis-business-v48-mobile.py
```

Le générateur refuse d’écraser une base existante. La variable historique `JARVIS_V45_DATA_DIR` est conservée pour compatibilité : elle doit contenir un chemin absolu. Ouvrir `http://127.0.0.1:8772/`, saisir la clé affichée dans le terminal, renseigner uniquement des paramètres fictifs et les mémoriser, sélectionner le client fictif, ajouter les prestations, afficher l’aperçu, vérifier et enregistrer le brouillon, puis créer et télécharger le PDF. Arrêter avec Ctrl+C. Les tests automatisés utilisent leurs propres dossiers temporaires, pas ce dossier de démonstration.

Ne pas ouvrir de port de box, de tunnel public ni de partage Internet. Le serveur n’écoute que loopback. Aucun lancement sur `0.0.0.0`.

Pour convertir un ancien devis brouillon V45/V46/V47 sans le déplacer ni le modifier, utiliser la commande autonome avec le chemin de son JSON, un fichier entreprise fictif et un fichier client fictif vérifié. Le fichier source doit posséder `etat`, `document`, `cree_le`, `lignes`, `taux_tva_simulation`. Les anciennes factures préparatoires restent dans les versions antérieures.

## Vérifications et limites

Suite : `python -m unittest discover -s tests -v`. Couverture V48 : contenu et taille A4, accents, XML échappé, coordonnées et mentions, validité et année bissextile, arrondis et TVA, gratuité, rejet des données incorrectes et états officiels, multipage et en-tête répété, pieds de page, longues désignations, erreurs de dépendance et d’écriture, conservation du PDF précédent, parcours HTTP authentifié, snapshots, lecture des anciens formats et conservation des sources.

Le workflow repris de V45 exécute la découverte de toute la suite sur Ubuntu et Windows, mais l’exécution GitHub Actions et l’essai réel Windows n’ont pas été lancés ici. Le navigateur a fait l’objet d’un contrôle de syntaxe JavaScript ; la validation interactive complète sur le PC reste à faire. Les PDF ont été analysés avec pypdf et l’exemple d’une page a été rendu visuellement.

V48 est un prototype de démonstration, pas un outil dont la conformité à la réglementation française est établie. Les obligations applicables aux devis, assurances, mentions, TVA, numérotation, délais et signatures restent à vérifier avant toute évolution vers une émission officielle. Les polices système couvrent le français ; les emojis sont refusés. Logo réel et émission officielle hors périmètre V48.
