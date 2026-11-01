# Bilan de validation V48

Branche active : `dev/business-v48-devis-professionnels`, base `6e7b3df`. Modifications locales indexées pour revue, sans commit, push ni fusion.

Les fichiers V45–V47 manquaient dans cette branche. Reprise des 18 fichiers depuis le commit V47 `b1739ae` puis comparaison octet par octet. Les modules, tests et dépendances antérieurs sont inchangés ; le README reçoit uniquement une entrée V48 supplémentaire. Aucune donnée client ni aucun brouillon existant ouvert, modifié, supprimé ou migré pendant les travaux.

## Ajouts V48

- `jarvis_v48_pdf.py` : `validate_settings`, `prepare`, `render_pdf`, `export_pdf`, commande autonome `main`.
- `jarvis-business-v48-mobile.py` : point d’entrée local distinct, paramètres entreprise via `/api/company`, snapshots client/entreprise lors de l’enregistrement et export avec le moteur V48. Fichiers V48 séparés, écoute `127.0.0.1:8772` uniquement.
- `tests/test_v48.py` : 14 tests supplémentaires.
- `examples/v48/` : trois JSON exclusivement fictifs, utilisables sans serveur ni base SQLite.
- Documentation V48, README et règles d’exclusion complétés.

Le PDF fictif final tient sur une page A4 et affiche 187,20 € HT, 37,44 € de TVA simulée et 224,64 € TTC. Le modèle inclut toutes les coordonnées configurables, la validité, les conditions, observations et signature de démonstration. Logo facultatif sous forme d’emplacement réservé. Aucun document officiellement émis.

## Contrôles exécutés

Environnement : Python 3.12, Linux, dépendances épinglées existantes. Installation isolée dans `work/venv`.

`python -m unittest discover -s tests -v` : **55 tests réussis, aucun échec** (41 V45–V47, 14 V48).

Couverture V48 : format A4, contenu français, accents et échappement, arrondis et taux TVA, validité et année bissextile, prix nuls, totaux recalculés, champs longs, multipage et répétition des en-têtes, pieds de page, erreurs de données et d’état officiel, dépendance absente, erreur d’écriture et préservation du PDF précédent, parcours HTTP authentifié, snapshots, sources préservées et anciens formats.

Le premier essai des tests HTTP sans capacité réseau locale a échoué à créer les sockets. Avec cette capacité activée, la suite complète passe. Les serveurs de test n’ont écouté que sur loopback, ports temporaires ; ils ont été arrêtés par les tests.

Autres contrôles : syntaxe JavaScript via `node --check`, PDF analysés par pypdf, rendu visuel de l’exemple avec `pdftoppm`, comparaison des fichiers V45–V47 et `git diff --cached --check` réussis.

## Limites restantes

- Essai interactif complet sur Windows 11 et contrôle dans son lecteur PDF à effectuer sur le PC.
- Workflow Ubuntu/Windows présent mais non exécuté sur GitHub dans cette session.
- Conformité réglementaire française non vérifiée ; émission officielle désactivée.
- Pas d’envoi réel, de signature électronique ou d’intégration de logo réel. Emojis refusés, polices système destinées aux textes français.
- V48 exporte les devis ; les factures préparatoires et historiques V45/V46 restent accessibles dans leurs lanceurs existants. Aucune migration automatique.

Le guide `V48-DEVIS-PROFESSIONNELS.md` contient les commandes PowerShell pour créer un environnement Python, exécuter les tests, produire le PDF autonome et démarrer l’interface avec un nouveau dossier temporaire de données fictives.
