# JARVIS Business V46 — accès mobile sécurisé (cadrage)

## Point de départ
Branche créée depuis le code V45 de la PR #1 (non fusionnée). Ne pas modifier V44 ni les bases originales. Un prototype local V46 a été ajouté sur cette branche ; **ce n'est pas encore un service distant sécurisé ni une application de production**.

## Objectif
Permettre ultérieurement la création, la vérification et le téléchargement de devis fictifs depuis un iPhone hors domicile, sans exposer le serveur prototype HTTP sur Internet.

## Contraintes
- Ne pas exposer le port 8769 publiquement, ne pas faire de redirection de port sur la box.
- En production, HTTPS de bout en bout, authentification individuelle, expiration/révocation de session, protection CSRF si cookies et contrôle d'accès des données.
- Retirer les jetons des paramètres URL, de l'historique navigateur et des journaux; aucune clé réelle en dépôt Git.
- Ne jamais mélanger données de démonstration et données clients réelles; aucun email ni facture définitive émis automatiquement.
- Conserver le binding loopback par défaut. Préférer accès privé via VPN/tunnel authentifié, à évaluer avant activation.
- Respecter les validations humaines pour tout envoi, toute émission et tout déploiement.

## Travail de développement restant
1. Documenter un schéma d'architecture PC/Cloud/iPhone avec modèle de menaces et modes dégradés si le PC est éteint.
2. Concevoir une authentification de session sécurisée et une API testable sans secrets intégrés au code.
3. Ajouter des tests d'accès non authentifié, de révocation, de fuite dans les URL et logs, et de traversée de chemins.
4. Tester les API sur Linux et Windows via GitHub Actions; vérifier la non-régression des 20 tests V45.
5. Prévoir le parcours Safari iPhone, puis tester sur appareil réel lorsqu'il sera disponible.

## Critères d'acceptation avant fusion
- CI Linux/Windows verte; tests de sécurité documentés.
- Aucun accès distant activé par défaut.
- Documentation de configuration et procédure de retour arrière.
- Validation manuelle des essais réseau/iPhone et revue de sécurité.

## État
Prototype local de déverrouillage et tests ajoutés, sans déploiement. La validation CI, la revue de sécurité et les tests iPhone restent nécessaires avant toute fusion.

## Prototype local V46 ajouté — 31 octobre 2026

- Fichier autonome `jarvis-business-v46-mobile.py` ; V45 reste inchangé.
- Écoute exclusivement sur `127.0.0.1:8770` (pas d'accès iPhone distant).
- Le serveur affiche l'adresse locale **sans** `?key=` et imprime séparément une clé de session à saisir dans le formulaire. La page d'accueil ne contient pas le secret et les API n'acceptent que l'en-tête `X-Jarvis-Key` (pas de jeton en paramètre URL).
- Le PDF est téléchargé via `fetch` avec en-tête d'authentification, puis URL `blob:` locale temporaire. Pas de secret dans les liens de téléchargement.
- Contrôle strict de l'en-tête HTTP `Host` sur le port effectif, pour réduire le risque de DNS rebinding ; `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, CSP incluant `frame-ancestors 'none'`.
- Brouillons, PDF et paramètres V46 sont stockés dans des chemins distincts de V45, dans le répertoire de démonstration. Le catalogue et les clients fictifs de la base de démonstration restent partagés en lecture.
- Tests automatisés : `tests/test_v46_security.py` (accès non authentifié, jeton URL refusé, en-tête Host, aperçu et téléchargement PDF fictif, absence de clé dans le HTML). Exécution prévue par le workflow `.github/workflows/v45.yml` sur Linux et Windows.

### Lancement local (données fictives uniquement)

1. Vérifier que la base fictive V45 a été créée par `python jarvis_v45_demo.py` dans un dossier de test, jamais sur des données réelles.
2. Lancer `python jarvis-business-v46-mobile.py` depuis le dossier du projet.
3. Ouvrir `http://127.0.0.1:8770/` sur **le même PC**, saisir la clé affichée dans CMD et déverrouiller.
4. Tester l'aperçu et le téléchargement du PDF fictif. Ne jamais publier la clé, ouvrir un port de la box ou utiliser de vrais clients.

### Limites avant toute utilisation distante

Le prototype reste en HTTP local, avec un secret en mémoire JavaScript et une politique CSP permettant les scripts inline. **Ce n'est pas une authentification de production ni une application iPhone accessible hors domicile.** Il faut encore une solution HTTPS avec authentification individuelle, sessions révocables, protection contre la force brute, revue de sécurité, déploiement isolé et tests Safari. Ne pas exposer `8770` sur un réseau ou Internet.
