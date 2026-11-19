# JARVIS Business V49 — facturation de démonstration

**Statut : expérimental. Toutes les factures et tous les paiements sont fictifs, non émis et impropres à un usage comptable ou client.**

## Périmètre actuellement présent dans le code

- Le module jarvis_v49_factures_demo.py crée une copie de démonstration depuis un devis V48 au statut BROUILLON_NON_EMIS. La confirmation humaine explicite confirmation=True est obligatoire.
- Le moteur jarvis_v48_pdf.prepare valide le devis et recalcule les montants ; les totaux éventuellement présents dans le JSON source ne sont pas utilisés comme référence.
- Un instantané du devis, du client et de l'entreprise est conservé dans un registre SQLite distinct, attendu sous le nom factures-demo-v49.sqlite3.
- La numérotation interne est fictive : DEMO-FAC-AAAA-000001. Une transaction BEGIN IMMEDIATE protège l'incrément concurrent ; un même devis ne peut pas être converti deux fois dans le registre.
- La fiche et l'historique calculent le montant payé fictivement, le solde et le statut. Chaque paiement exige une confirmation humaine et ne peut pas dépasser le solde.
- preparer_avoir_fictif renvoie uniquement un aperçu non enregistré, sans numéro et sans émission.
- jarvis_v49_pdf_demo.py construit un PDF A4 en mémoire dans la palette bleu foncé/turquoise de V48. Il reprend les informations entreprise/client, un emplacement de logo facultatif, les totaux, le statut fictif et un pied de page répété avec pagination et avertissement de non-émission sur chaque page. Le tableau répète son en-tête sur les pages suivantes. Le rendu ne crée pas de facture, ne modifie pas les paiements et n'envoie rien.

## Protection du registre SQLite

Le registre porte deux marqueurs : PRAGMA application_id = 1247163449 (signature ASCII JV49) et PRAGMA user_version = 49.

- La première création utilise os.open(..., O_CREAT | O_EXCL) : un fichier déjà présent n'est jamais traité comme un registre neuf.
- Un fichier existant n'est accepté que si les deux marqueurs correspondent exactement à V49.
- Une base SQLite étrangère, un fichier ordinaire non SQLite, un chemin symbolique ou un registre d'une autre version est refusé avant _initialiser ; aucun schéma n'y est ajouté.
- Si un autre thread vient de créer le registre, le connecteur attend brièvement le marqueur V49. La création concurrente reste couverte par le test de numérotation parallèle.
- Les tests vérifient la conservation octet par octet d'une base étrangère et d'un fichier non SQLite préexistants.

Les anciens fichiers de test V49 créés avant l'ajout des marqueurs ne sont pas migrés automatiquement : ils sont refusés sans modification. Pour un nouvel essai, choisir un dossier temporaire dédié et vide. Ne jamais pointer V49 vers une base Business existante, V45–V48 ou une base contenant des données réelles.

## Tests présents

Commande prévue dans un environnement isolé :

    python -m pip install -r requirements-v45-test.txt
    python tests/run_regression.py

Décompte statique des méthodes de test présentes :

- V45 : 20
- V46 : 12
- V47 : 9
- V48 : 14
- V49 métier : 17
- V49 PDF : 2
- **Total : 74 méthodes**, dont 55 pour la régression V45–V48 et 19 nouvelles pour V49.

Les tests PDF utilisent pypdf pour extraire les informations et les montants, vérifier la mention de non-émission, contrôler la pagination et confirmer que le rendu ne modifie pas la fiche de facture. Le test multipage utilise 40 lignes fictives avec des désignations longues.

## Validation CI — 19 novembre 2026

GitHub Actions 44434856805, commit testé 322f212663df6e3f6a3358be47f3b038379567cd :

| Environnement | Commande | Résultat |
| --- | --- | --- |
| Ubuntu latest | python tests/run_regression.py | **74 tests — OK — 9,079 s** |
| Windows latest | python tests/run_regression.py | **74 tests — OK — 27,787 s** |

Les deux jobs ont terminé avec la conclusion success. Cette exécution valide les 55 tests de régression V45–V48, les 17 tests métier V49 et les 2 tests PDF V49. Les tests PDF ont confirmé l'extraction des informations et montants, la pagination multipage, la présence du pied de page de non-émission sur chaque page et l'absence de modification de la fiche pendant le rendu.

Cette validation CI ne remplace pas une inspection visuelle du PDF sur le PC Windows 11 de l'utilisateur.

## Limites fonctionnelles restantes

- Pas d'interface de facturation V49 intégrée à Brave ou à l'interface mobile, pas d'API V49 ni de parcours iPhone.
- Le contrôle automatique du texte et de la pagination ne remplace pas une inspection visuelle du PDF sur Windows 11 et un lecteur PDF réel.
- Pas de contrôle de conformité à la réglementation française, pas d'émission officielle, pas d'envoi, pas de paiement réel et pas d'avoir effectif.
- La numérotation est un identifiant de simulation uniquement, jamais une numérotation de factures officielles.

## Prochaines étapes sûres

1. Effectuer un essai visuel manuel sur le PC Windows 11 avec un nouveau dossier de données fictives et comparer le rendu avec V48.
2. Après validation, intégrer une interface locale de consultation et de validation humaine, toujours sans émission ni envoi.
3. Tester ensuite l'affichage et le parcours sur Windows 11 et iPhone.

**Règle de sécurité : aucune facture officielle, aucun envoi, aucun déploiement public, aucune fusion vers main, aucune migration des données V45–V48.**
