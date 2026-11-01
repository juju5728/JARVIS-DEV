# Résultats de validation — 30 octobre 2026

Base de travail : `87e9cbdbb29e227873bd195d800b85972d6cf3c0`, branche `dev/business-v45-fiabilisation`. Le diagnostic complet daté du 30 octobre n'était pas présent parmi les documents fournis ; la couverture porte sur les cinq priorités demandées et les défauts constatés dans V44/V39. Aucun accès aux données historiques n'a été nécessaire.

Environnement : Cloud Linux, Python 3.12, ReportLab 4.4.9, Pillow 12.3.0, charset-normalizer 3.5.2, pypdf 6.10.0. Dépendances exactes consignées dans les fichiers requirements. Utilisation des dépendances déjà installées ; une installation depuis un environnement vierge n'a pas été effectuée. Le workflow GitHub prévoit Linux et Windows, son résultat devra être vérifié après ouverture de la PR.

Commande : `python -m unittest discover -s tests -v`.

**Résultat final : 12 tests, 1,488 s, OK.** Les sous-cas des cinq vecteurs d'arrondi et des valeurs invalides sont exécutés dans ces 12 tests.

| Test | Résultat et portée |
| --- | --- |
| Authentification, santé et limite HTTP | OK ; 403 sans jeton, santé valide, rejet >60 000 octets, loopback |
| Concurrence processus | OK ; 4 processus × 20 écritures sur le même JSON |
| Concurrence HTTP | OK ; 12 paramètres et 12 brouillons, réponses cohérentes et identifiants uniques |
| Concurrence threads/lecteurs | OK ; 8 threads × 30 écritures, lectures de JSON complets |
| Générateur et santé CLI | OK ; échec sans base, succès après création fictive, refus de réécraser |
| Parcours aperçu/enregistrement/PDF/téléchargement | OK ; égalité des calculs, client fictif et montants extraits du PDF |
| Échec simulé de remplacement JSON | OK ; version antérieure préservée, temporaire nettoyé |
| Arrondi par ligne puis TVA globale | OK ; trois demi-centimes donnent HT 3 c, TVA 1 c, TTC 4 c |
| Configuration indépendante du répertoire courant | OK ; sous-processus dans un autre dossier |
| Vecteurs prix/quantité/TVA | OK ; 1,005, 2,675, demi-centime, zéro et TVA à mi-centime |
| Paramètres et analyse de dictée | OK ; tarif mémorisé, pas de doublon main-d'œuvre, corruption détectée |
| Validation | OK ; NaN, infini, zéro, négatif, dépassement et référence invalide rejetés |

Vérifications complémentaires : compilation des cinq modules Python V45, `node --check` sur le JavaScript extrait, `python -m pip check` (aucune dépendance cassée), `git diff --check`.

L'exécution initiale en sandbox a refusé la création du socket local (`PermissionError`). L'exécution autorisée avec le serveur exclusivement sur 127.0.0.1 a permis de réaliser les tests HTTP. Une première exécution a détecté un doublon dans l'analyse de la ligature « œ » ; correction V45 puis succès de la suite.

Limites : pas de test matériel Windows des verrous, pas d'interface Tkinter interactive, pas de Safari/iPhone, dictée microphone, partage Mail ni contrôle visuel du PDF sur téléphone. Le PDF a été généré et son contenu textuel vérifié. Pas de coupure électrique simulée ni de test sur partage réseau. Pas de validation de VPN/SSH réel. Pas de tests de l'ensemble des anciens assistants vocaux/concours ; leurs sources sont conservées. Aucun e-mail envoyé, aucune donnée réelle utilisée ou modifiée, aucun serveur exposé publiquement, aucune fusion vers main.

## Correctif Windows de la PR #1

L'exécution GitHub Actions initiale [41125630994](https://github.com/juju5728/JARVIS-DEV/actions/runs/41125630994) confirme Linux réussi et Windows échoué : `PermissionError` à l'ouverture de `thread.json` pendant un remplacement et `WinError 32` au nettoyage de `business.db`.

Corrections : les lecteurs JSON prennent désormais le même verrou fichier/processus que les écrivains, de l'ouverture à la fermeture. Sous Windows, le verrou porte sur l'octet zéro sans écriture préalable d'initialisation (le verrouillage au-delà de EOF est supporté). Les transactions SQLite passent par un gestionnaire commun qui ferme explicitement la connexion dans `finally`, après commit ou rollback. Cela couvre mobile, PDF, générateur et fixture des tests. L'URI SQLite en lecture seule provient de `Path.as_uri()` afin d'échapper correctement les chemins. Le serveur de test attend ses threads HTTP avant le nettoyage. La matrice CI conserve Linux et Windows, avec `fail-fast: false` pour obtenir les deux résultats même en cas d'échec.

Nouveaux contrôles : attente réelle du lecteur pendant un verrou d'écriture, lectures et écritures dans plusieurs processus démarrés ensemble, compteur partagé sans perte de mise à jour sous verrou, libération après JSON invalide, fermeture SQLite sur succès et exception avec références conservées, commit/rollback/lecture seule, fermeture des lecteurs applicatifs lors d'erreurs SQL et renommage/suppression immédiats des bases fictives. Aucun recours à `gc.collect()`, aucune erreur de nettoyage ignorée et aucun test Windows désactivé.

La suite étendue et les liens vers les exécutions GitHub Actions Linux/Windows sont consignés dans la description de la PR #1, après validation du commit corrigé. Les limites concernant iPhone, microphone et interface Tkinter interactive restent applicables.
