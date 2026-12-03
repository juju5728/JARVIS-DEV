# JARVIS Concours V9 — expérimentation indépendante

**Statut : prototype en branche séparée, sans fusion ni déploiement.** Les versions V1 à V8.1 et leur base SQLite restent inchangées.

## Recherche (optionnelle)

Depuis le dossier du dépôt, avec Python 3.12 :

    python jarvis_concours_v9.py --rechercher

La commande lit au maximum trois flux RSS publics de Google Actualités (France, Europe, international), filtre les titres et enregistre uniquement des **pistes non vérifiées** dans jarvis-concours-data/v9-pistes.json. Le fichier est ignoré par Git. Les résultats peuvent être nuls, hors sujet ou inaccessibles. Aucune participation n'est envoyée, aucun compte n'est créé, aucune clé n'est utilisée. Sans --rechercher, le programme affiche l'aide sans accès réseau.

Si un flux RSS est mal formé, V9 consigne l'erreur de ce flux et poursuit les deux autres sources ; une réponse XML invalide ne bloque donc plus toute la collecte.

## Conditions de vérification

Une annonce RSS n'est jamais une preuve de gratuité ni d'éligibilité. jarvis_concours_v9_core.statut_verification renvoie :

- **Exclu** si les résidents français sont exclus, si achat/frais sont requis ou si la date est dépassée ;
- **À vérifier** si une condition est inconnue, si le règlement n'est pas indiqué, si la date ou la preuve humaine manque ;
- **Confirmé manuellement** seulement si une personne déclare avoir lu le règlement officiel, consigné une preuve et vérifié la résidence en France, la gratuité, l'absence d'achat/frais et une date future.

Ce statut est une **déclaration humaine**, pas une garantie juridique. Une échéance absente ou fournie dans un type non texte reste « À vérifier » ; une valeur mal typée ne doit jamais provoquer une confirmation automatique ni interrompre le contrôle. Le collecteur n'attribue jamais lui-même le statut confirmé. Les données existantes, y compris les annotations humaines, ne sont pas écrasées lors d'une nouvelle collecte. Depuis la correction V9, les anciennes fiches restent aussi conservées si leur URL historique n'est plus acceptée par le filtre actuel ; seules les nouvelles pistes sont filtrées. Une liste de fiches existantes corrompue provoque une erreur plutôt qu'une perte silencieuse.

Le lecteur et le sauvegardeur V9 refusent les liens symboliques sur le fichier de pistes et sur tous les dossiers ancêtres, pas seulement le parent immédiat. La sauvegarde contrôle toute la chaîne avant et après la création des dossiers : une destination imbriquée sous un alias symbolique ne peut donc pas lire ou créer un fichier dans le répertoire réel ciblé.

## Tests sans réseau

    python -m unittest discover -s tests_concours -v

Les **19 tests** couvrent les liens privés, les doublons RSS, les lots, les dates, les frais, les preuves, la conservation des fiches humaines, l'absence de nouveaux résultats, les fichiers existants corrompus, l'échec d'une sauvegarde atomique, le refus des liens symboliques à tous les niveaux du chemin, des segments parent '..' et la poursuite de collecte après un flux XML mal formé. Le test ajouté vérifie qu'une lecture ou sauvegarde avec segment '..' est refusée sans modifier le fichier cible ni créer de dossier intermédiaire.

### Validation CI antérieure — 19 novembre 2026

GitHub Actions 44435253180, commit testé a6d6233893d2ef3e7bbc7dee34291efc3d3f04ed :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python -m unittest discover -s tests_concours -v | **15 tests — OK — 0,019 s** |
| Windows latest | python -m unittest discover -s tests_concours -v | **15 tests — OK — 0,084 s** |

### Validation CI — 20 novembre 2026

GitHub Actions 44652200927, commit testé 8bb6e951ad13888e8a4665e401006447b1d83b06 :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python -m unittest discover -s tests_concours -v | **16 tests — OK — 0,024 s** |
| Windows latest | python -m unittest discover -s tests_concours -v | **16 tests — OK — 0,096 s** |

Le nouveau test utilise trois réponses RSS simulées : la première est mal formée, la deuxième contient deux pistes fictives et la troisième est vide. Il vérifie que l'erreur est consignée et que les sources suivantes restent traitées. Les tests sont hors ligne et utilisent des flux XML fictifs ; aucun concours réel n'a été consulté ou validé.

### Validation CI — 21 novembre 2026

GitHub Actions **44850792996**, commit testé `97a57bbfe33e443ca1b9568bb428f77276ead372` :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python -m unittest discover -s tests_concours -v | **17 tests — OK — 0,017 s** |
| Windows latest | python -m unittest discover -s tests_concours -v | **17 tests — OK — 0,082 s** |

Le nouveau cas couvre les échéances absentes ou mal typées (`None`, entier, liste et objet) : la piste reste « À vérifier » et aucune exception n'est propagée. La première tentative 44850738181 a échoué uniquement à cause d'une assertion de test trop stricte sur le message associé aux valeurs absentes ; l'assertion a été corrigée, puis les 17 tests ont réussi sur les deux systèmes.

### Validation CI — 22 novembre 2026

GitHub Actions **44973388152**, commit testé `644b3017eb9ec618f694485fa98ee9d0716af32e` :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python -m unittest discover -s tests_concours -v | **18 tests — OK — 0,015 s** |
| Windows latest | python -m unittest discover -s tests_concours -v | **18 tests — OK — 0,094 s** |

Le nouveau test confirme qu'une lecture et une sauvegarde à travers un ancêtre symbolique sont refusées ; le contenu cible reste inchangé et aucun nouveau dossier n'est créé dans la cible réelle. Les 18 tests sont hors ligne et utilisent des données XML/JSON fictives ; aucun concours réel n'a été consulté ou validé.

## Suite envisagée

Intégration facultative dans l'interface Concours, revue manuelle du règlement, historisation de la date de contrôle et accès iPhone sécurisé **uniquement après validation**. Aucune automatisation de formulaire, CAPTCHA, paiement ou inscription n'est prévue.


### Durcissement des chemins — 26 novembre 2026

La fonction `_refuser_chemin_symbolique` normalise désormais les chemins en absolu, refuse explicitement les segments `..` avant toute lecture ou création, puis contrôle le fichier et tous ses ancêtres contre les liens symboliques. Le test utilise un fichier JSON fictif temporaire et vérifie que la lecture et la sauvegarde sont refusées sans changer les octets de la cible ni créer le dossier intermédiaire.

Le workflow `.github/workflows/concours-v9.yml` déclenche également les tests hors ligne lors d'un push sur `dev/concours-v9-verification`, en plus des pull requests et du déclenchement manuel.

### Validation CI — 26 novembre 2026

GitHub Actions **45735193301**, HEAD de branche `b538e853070403cc27c67c1d3626f4892d049665` (incluant le correctif code/tests `ed9b6f06ea71a76e73b3d56812ca3bc622a50204`) :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python -m unittest discover -s tests_concours -v | **19 tests — OK — 0,023 s** |
| Windows latest | python -m unittest discover -s tests_concours -v | **19 tests — OK — 0,090 s** |

Les deux jobs ont terminé avec la conclusion `success`. Cette exécution a aussi confirmé le nouveau déclenchement sur push. Les tests sont hors ligne et utilisent uniquement des flux et pistes fictifs. Aucun concours réel n'a été vérifié, aucune inscription n'a été effectuée et la confirmation reste humaine.
