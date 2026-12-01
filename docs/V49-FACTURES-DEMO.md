# JARVIS Business V49 — facturation de démonstration

**Statut : expérimental. Toutes les factures et tous les paiements sont fictifs, non émis et impropres à un usage comptable ou client.**

## Périmètre actuellement présent dans le code

- Le module jarvis_v49_factures_demo.py crée une copie de démonstration depuis un devis V48 au statut BROUILLON_NON_EMIS. La confirmation humaine explicite confirmation=True est obligatoire. La référence source doit commencer par DEMO- et les noms du client et de l'entreprise doivent comporter une mention explicite « fictif/fictive » ou « démonstration » ; les données réelles sont refusées avant toute ouverture du registre.
- Le moteur jarvis_v48_pdf.prepare valide le devis et recalcule les montants ; les totaux éventuellement présents dans le JSON source ne sont pas utilisés comme référence.
- Un instantané du devis, du client et de l'entreprise est conservé dans un registre SQLite distinct, attendu sous le nom factures-demo-v49.sqlite3.
- La numérotation interne est fictive : DEMO-FAC-AAAA-000001. Une transaction BEGIN IMMEDIATE protège l'incrément concurrent ; un même devis ne peut pas être converti deux fois dans le registre.
- La fiche et l'historique calculent le montant payé fictivement, le solde et le statut. Chaque paiement exige une confirmation humaine et ne peut pas dépasser le solde.
- preparer_avoir_fictif renvoie uniquement un aperçu non enregistré, sans numéro et sans émission.
- jarvis_v49_pdf_demo.py construit un PDF A4 en mémoire dans la palette bleu foncé/turquoise de V48. Il reprend les informations entreprise/client, un emplacement de logo facultatif, les totaux, le statut fictif et un pied de page répété avec pagination et avertissement de non-émission sur chaque page. Le tableau répète son en-tête sur les pages suivantes. Le rendu ne crée pas de facture, ne modifie pas les paiements et n'envoie rien.

## Interface locale V49 — première étape

Le module jarvis_v49_mobile.py fournit une interface web locale de démonstration :

- Le serveur refuse tout bind autre que 127.0.0.1, génère une clé aléatoire affichée dans la console et exige l'en-tête X-Jarvis-Key pour les API.
- Chaque page reçoit un nonce CSP aléatoire pour ses blocs `<script>` et `<style>` ; `unsafe-inline` est supprimé et les réponses API/PDF utilisent une politique `default-src 'none'`.
- Toutes les réponses HTML, API et PDF ajoutent `Cross-Origin-Opener-Policy: same-origin`, `Cross-Origin-Resource-Policy: same-origin` et une `Permissions-Policy` qui désactive caméra, microphone et géolocalisation.
- L'hôte HTTP est contrôlé ; les jetons dans l'URL, les ressources web externes et les routes d'envoi sont absents.
- L'interface lit uniquement les trois exemples versionnés examples/v48/devis-brouillon.json, client-fictif.json et entreprise-fictive.json. Elle refuse un devis qui n'est pas un brouillon, une référence sans préfixe DEMO- ou des identités qui ne sont pas explicitement fictives.
- Elle ne lit pas les brouillons V48 locaux, la base clients Business, les paramètres entreprise de l'utilisateur ni les données V45–V48.
- Le registre de cette interface est isolé dans jarvis-business-data/v49-demo-ui/factures-demo-v49.sqlite3. Le dossier doit porter le nom v49-demo-ui ; un registre préexistant non marqué V49 est refusé sans modification.
- Création de simulation, ajout d'un paiement fictif et aperçu d'avoir demandent chacun une confirmation humaine explicite. L'avoir reste un aperçu non enregistré.
- Le PDF est rendu en mémoire et renvoyé uniquement au navigateur local. Aucun fichier PDF métier n'est créé par le serveur ; aucun e-mail, partage ou envoi n'est disponible.

Démarrage depuis la racine du dépôt :

    python jarvis_v49_mobile.py

L'interface s'ouvre sur http://127.0.0.1:8773/. La clé temporaire est affichée dans la console. Arrêter avec Ctrl+C. Le serveur HTTP n'est pas chiffré et doit rester strictement local. L'accès depuis un iPhone ou un autre appareil n'est pas activé.

## Protection du registre SQLite

Le registre porte deux marqueurs : PRAGMA application_id = 1247163449 (signature ASCII JV49) et PRAGMA user_version = 49.

- La première création utilise os.open(..., O_CREAT | O_EXCL) : un fichier déjà présent n'est jamais traité comme un registre neuf.
- Un fichier existant n'est accepté que si les deux marqueurs correspondent exactement à V49.
- Tout lien symbolique sur le fichier de base ou sur l'un de ses dossiers parents est refusé avant l'ouverture SQLite.
- Une base SQLite étrangère, un fichier ordinaire non SQLite, un chemin contenant un lien symbolique ou un registre d'une autre version est refusé avant _initialiser ; aucun schéma n'y est ajouté.
- Si un autre thread vient de créer le registre, le connecteur attend brièvement le marqueur V49. La création concurrente reste couverte par le test de numérotation parallèle.
- Les tests vérifient la conservation octet par octet d'une base étrangère et d'un fichier non SQLite préexistants, ainsi que le refus d'un dossier parent symbolique sans modification de la base cible.
- Un test vérifie qu'une référence sans préfixe DEMO- ou des noms de client/entreprise sans marqueur fictif sont refusés avant la création du registre.
- L'interface détecte aussi les dossiers symboliques, y compris les liens cassés, avant de créer son registre dédié.

Les anciens fichiers de test V49 créés avant l'ajout des marqueurs ne sont pas migrés automatiquement : ils sont refusés sans modification. Pour un nouvel essai, choisir un dossier temporaire dédié et vide. Ne jamais pointer V49 vers une base Business existante, V45–V48 ou une base contenant des données réelles.

## Tests présents

Commande prévue dans un environnement isolé :

    python -m pip install -r requirements-v45-test.txt
    python tests/run_regression.py

Décompte des méthodes de test présentes :

- V45 : 20
- V46 : 12
- V47 : 9
- V48 : 14
- V49 métier : 20
- V49 PDF : 2
- V49 interface locale : 15
- **Total : 92 méthodes**, dont 55 pour la régression V45–V48 et 37 nouvelles pour V49.

Les 15 tests HTTP de l'interface couvrent l'authentification, la restriction Host, le refus du jeton en URL, les données fictives, l'absence de création de base lors d'une simple consultation, la confirmation humaine, la génération PDF en mémoire, les paiements et soldes, l'aperçu d'avoir non persistant, la préservation d'un registre étranger, le refus d'identités non fictives, le dossier dédié, l'absence de route d'envoi, la CSP à nonce unique par page, les en-têtes de sécurité HTML/API/PDF, le refus d'un ancêtre symbolique pour les exemples et le refus des segments de chemin '..'.

Les tests PDF utilisent pypdf pour extraire les informations et les montants, vérifier la mention de non-émission, contrôler la pagination et confirmer que le rendu ne modifie pas la fiche de facture. Le test multipage utilise 40 lignes fictives avec des désignations longues.

## Validation CI — 20 novembre 2026

GitHub Actions 44651726926, commit testé 71d2598450636b26a677383840ee0093968b3611 :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python tests/run_regression.py | **85 tests — OK — 13,113 s** |
| Windows latest | python tests/run_regression.py | **85 tests — OK — 35,037 s** |

Les deux jobs ont terminé avec la conclusion success. Cette exécution valide les 55 tests de régression V45–V48, les 17 tests métier V49, les 2 tests PDF V49 et les 11 tests de l'interface locale.

Une première exécution du nouveau lot (44651525746) avait réussi sur Ubuntu mais échoué au nettoyage Windows avec deux WinError 32 : deux tests conservaient une connexion SQLite ouverte. Les fixtures ont été corrigées avec une fermeture explicite via contextlib.closing ; la relance 44651726926 est verte sur Ubuntu et Windows.

Cette validation CI ne remplace pas une inspection visuelle du PDF sur le PC Windows 11 de l'utilisateur, ni un essai manuel de l'interface dans son navigateur.

## Validation CI — 21 novembre 2026

GitHub Actions **44850565419**, commit testé `a5de6a8c8574f0435fbb86f126ab6c780c3c90f7` :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python tests/run_regression.py | **86 tests — OK — 14,524 s** |
| Windows latest | python tests/run_regression.py | **86 tests — OK — 35,260 s** |

Le test ajouté vérifie deux pages consécutives : les nonces CSP sont aléatoires et distincts, les blocs script/style portent le nonce correspondant, aucune directive `unsafe-inline` n'est autorisée et les réponses API n'autorisent aucune ressource par défaut. Les 55 tests V45–V48 restent inclus dans cette exécution.

## Validation CI — 22 novembre 2026

GitHub Actions **44973235758**, commit testé `09b099b38f7d550f7050b8db57afae9b5848e0db` :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python tests/run_regression.py | **88 tests — OK — 14,621 s** |
| Windows latest | python tests/run_regression.py | **88 tests — OK — 31,745 s** |

Cette exécution comprend les 55 tests de régression V45–V48 et les 33 tests V49 (19 métier, 2 PDF, 12 interface). Les deux jobs ont terminé avec la conclusion `success`.

Les deux nouveaux tests métier vérifient :
- le refus d'un chemin dont un dossier parent est symbolique, en lecture comme en création, sans modifier la base réelle cible ;
- le refus d'une référence source qui ne commence pas par DEMO- et d'identités client/entreprise sans marqueur fictif, avant toute création de registre.

## Validation CI — 23 novembre 2026

GitHub Actions **45094239132**, HEAD testé `36c20278f256cea2840e9a64cabc65e18b49b301` :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python tests/run_regression.py | **89 tests — OK — 14,933 s** |
| Windows latest | python tests/run_regression.py | **89 tests — OK — 29,911 s** |

Les deux jobs ont terminé avec la conclusion `success`. Le nouveau test HTTP vérifie les en-têtes COOP/CORP/Permissions-Policy sur la page, l'API et le PDF, ainsi que le nom de fichier de téléchargement. Les 55 tests V45–V48 restent inclus et inchangés.

## Limites fonctionnelles restantes

- Pas d'accès aux vrais brouillons V48, pas de synchronisation avec la base clients, pas d'API V49 exposée au réseau.
- Pas d'accès distant ni de parcours iPhone ; le serveur reste sur 127.0.0.1.
- Le rendu PDF doit encore être inspecté visuellement sur le PC Windows 11.
- Pas de contrôle de conformité à la réglementation française, pas d'émission officielle, pas d'envoi, pas de paiement réel et pas d'avoir effectif.
- La numérotation est un identifiant de simulation uniquement, jamais une numérotation de factures officielles.

## Prochaines étapes sûres

1. Effectuer un essai visuel manuel du PDF et de l'interface sur le PC Windows 11 avec les seuls exemples fictifs.
2. Après validation humaine, étudier une intégration locale de devis V48 avec filtrage explicite des données fictives, sans migration ni modification des anciennes bases.
3. Tester le parcours mobile uniquement après décision sur un mode d'accès local sécurisé ; le serveur actuel ne rend pas l'interface accessible depuis l'iPhone.

**Règle de sécurité : aucune facture officielle, aucun envoi, aucun déploiement public, aucune fusion vers main, aucune migration des données V45–V48.**


## Durcissement des chemins — 26 novembre 2026

Le contrôle de chemins est maintenant centralisé dans `_chemin_sans_lien_symbolique` :

- normalisation en chemin absolu avant contrôle ;
- refus explicite des segments `..` ;
- contrôle de chaque composant, du fichier jusqu'aux ancêtres ;
- application au registre SQLite, au dossier de données de l'interface et aux exemples fictifs chargés par l'interface.

Deux tests métier/interface vérifient le refus des segments parent sans création de dossier ou de registre. Un troisième test vérifie qu'un dossier d'exemples dont un ancêtre est un lien symbolique est refusé avant lecture. Tous les tests utilisent des répertoires temporaires et des exemples fictifs.

## Validation CI — 26 novembre 2026

GitHub Actions **45734796932**, commit code/tests `485731051bbbf1f1409041fd6cdd1044f3496526` :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python tests/run_regression.py | **92 tests — OK — 16,541 s** |
| Windows latest | python tests/run_regression.py | **92 tests — OK — 36,627 s** |

Les deux jobs ont terminé avec la conclusion `success`. Les 55 tests V45–V48 sont inclus et inchangés.

Le workflow `.github/workflows/v45.yml` déclenche désormais aussi la régression lors d'un push sur `dev/business-v49-factures-professionnelles`, en plus des événements de pull request et du déclenchement manuel. Cela évite de dépendre uniquement de l'événement PR pour valider les prochains commits V49.


## Audit branche et validation CI — 1er décembre 2026

Contrôle effectué le 1er décembre 2026 sur le dépôt privé :

- HEAD V49 : `12f8a42b77dbd89cfe1cb7f98de475f3938ca0ae` (`docs(v49): documenter le durcissement des chemins et les 92 tests`).
- Comparaison avec `dev/business-v48-devis-professionnels` : V49 est en avance de 42 commits et en retard de 0 ; l'ancêtre commun est le HEAD V48 `2734b9459065e83c35948f0ea3ca48dd06ae529f`.
- La comparaison V48→V49 ne montre aucune modification des modules métier V45–V48 ni de leurs tests. Les changements portent sur les fichiers V49, la documentation V49, le runner de régression, le workflow et `.gitignore`.
- La PR #6 reste **ouverte et en brouillon**, avec pour base `dev/business-v48-devis-professionnels`. Elle n'est pas fusionnée.
- GitHub Actions **45735057628**, déclenchée par la PR et associée au HEAD `12f8a42` : les jobs `regression (windows-latest)` et `regression (ubuntu-latest)` ont terminé avec la conclusion `success`. La commande exécutée est `python tests/run_regression.py` ; le décompte documenté est de 92 tests, dont 55 de régression V45–V48.
- Comparaison avec `main` : les branches sont divergentes (V49 en avance de 44 commits et en retard de 7). Aucune fusion, aucun rebase et aucune modification de `main` n'ont été effectués.

Depuis le commit de validation, aucune modification du code métier ou des tests n'est enregistrée. La validation visuelle du PDF et du parcours interface sur le PC Windows 11 reste à faire manuellement. Aucun test iPhone n'est possible tant que le serveur reste limité à `127.0.0.1`.

Cette entrée est un relevé documentaire ; elle n'ajoute aucune fonctionnalité et ne remplace pas les essais manuels.
