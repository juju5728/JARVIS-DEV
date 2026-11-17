# JARVIS Business V49 — facturation de démonstration

**Statut : expérimental. Toutes les factures et tous les paiements sont fictifs, non émis et impropres à un usage comptable ou client.**

## Périmètre actuellement présent dans le code

- `jarvis_v49_factures_demo.py` crée une copie de démonstration depuis un devis V48 au statut `BROUILLON_NON_EMIS`. La confirmation humaine explicite `confirmation=True` est obligatoire.
- Le moteur `jarvis_v48_pdf.prepare` valide le devis et recalcule les montants ; les totaux éventuellement présents dans le JSON source ne sont pas utilisés comme référence.
- Un instantané du devis, du client et de l'entreprise est conservé dans un registre SQLite distinct, attendu sous le nom `factures-demo-v49.sqlite3`.
- La numérotation interne est fictive : `DEMO-FAC-AAAA-000001`. Une transaction `BEGIN IMMEDIATE` protège l'incrément concurrent ; un même devis ne peut pas être converti deux fois dans le registre.
- La fiche et l'historique calculent le montant payé fictivement, le solde et le statut. Chaque paiement exige une confirmation humaine et ne peut pas dépasser le solde.
- `preparer_avoir_fictif` renvoie uniquement un aperçu non enregistré, sans numéro et sans émission.
- `jarvis_v49_pdf_demo.py` construit un PDF A4 **en mémoire** avec une palette bleu foncé/turquoise et la mention visible **« DÉMONSTRATION — NON ÉMISE — NE PAS ENVOYER »**. Le rendu ne crée pas de facture, ne modifie pas les paiements et n'envoie rien.

## Limitation de sécurité connue — registre SQLite

Le code refuse un chemin symbolique et impose le nom `factures-demo-v49.sqlite3`, mais **il ne vérifie pas encore qu'un fichier ordinaire déjà présent à cet emplacement appartient à V49** : SQLite peut ouvrir ce fichier existant et le schéma peut être modifié par `CREATE TABLE IF NOT EXISTS`.

En attendant une correction testée (marqueur d'application et refus des bases préexistantes non reconnues), utiliser uniquement un **nouveau dossier temporaire dédié et vide** pour les essais. Ne jamais pointer V49 vers une base Business existante, V45–V48 ou une base contenant des données réelles. Cette limite doit être corrigée avant tout usage local autre qu'un test isolé.

## Tests présents et état réel de validation

Commande prévue dans un environnement isolé :

```powershell
python -m pip install -r requirements-v45-test.txt
python -m unittest discover -s tests -v
```

Décompte statique des méthodes de test présentes sur cette branche (comptage des définitions `test_*`) :

- V45 : 20
- V46 : 12
- V47 : 9
- V48 : 14
- V49 métier : 14
- V49 PDF : 1
- **Total : 70 méthodes**, dont 55 pour la régression V45–V48 et 15 nouvelles pour V49.

`.github/workflows/v45.yml` prévoit cette commande sur Ubuntu et Windows, lors d'une pull request ou d'un lancement manuel. **Aucun résultat GitHub Actions ni statut de vérification n'est actuellement associé au HEAD V49 contrôlé le 17 novembre 2026**. Les tests sont donc présents, mais leur réussite sur ce HEAD n'est pas établie.

Le rapport historique `docs/V48-RESULTATS.md` mentionne 55 tests réussis avant V49 (41 V45–V47 et 14 V48). Ce résultat antérieur ne valide ni les ajouts V49 ni la suite complète actuelle. L'ancien compte-rendu de dix tests V49 avec une doublure minimale du moteur V48 ne constitue pas une validation de la branche actuelle contre les vrais modules.

## Limites fonctionnelles restantes

- Pas d'interface de facturation V49 intégrée à Brave ou à l'interface mobile, pas d'API V49 ni de parcours iPhone.
- Le test PDF actuel vérifie la génération en mémoire et l'absence de modification de la fiche. Il ne vérifie pas encore l'extraction du texte, la pagination, les longues désignations ni le rendu visuel comparé à V48.
- Pas de contrôle de conformité à la réglementation française, pas d'émission officielle, pas d'envoi, pas de paiement réel et pas d'avoir effectif.
- La numérotation est un identifiant de simulation uniquement, jamais une numérotation de factures officielles.

## Prochaines étapes sûres

1. Ajouter un marqueur d'appartenance au registre V49 et refuser explicitement tout fichier SQLite préexistant non reconnu ; tester la création initiale concurrente et la préservation octet par octet d'une base préexistante.
2. Compléter les tests PDF avec extraction du texte, totaux, mention de non-émission, longues lignes et multipage ; rapprocher le pied de page et les informations d'entreprise du modèle V48.
3. Exécuter réellement `python -m unittest discover -s tests -v` sur Ubuntu et Windows avec les dépendances épinglées, puis examiner les journaux et corriger uniquement sur la branche V49.
4. Après validation de la suite, intégrer une interface locale de consultation et de validation humaine, toujours sans émission ni envoi.
5. Tester ensuite l'affichage et le parcours sur Windows 11 et iPhone.

**Règle de sécurité : aucune facture officielle, aucun envoi, aucun déploiement public, aucune fusion vers `main`, aucune migration des données V45–V48.**
