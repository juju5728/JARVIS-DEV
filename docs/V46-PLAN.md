# JARVIS Business V46 — accès mobile sécurisé (cadrage)

## Point de départ
Branche créée depuis le code V45 de la PR #1 (non fusionnée). Ne pas modifier V44 ni les bases originales. Cette première étape est une spécification, **pas une implémentation ni un service accessible depuis Internet**.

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
Cadrage initial seulement. Aucun code V46 déployé. Ne pas fusionner cette branche sans développement, tests et vérification sur appareil réel.
