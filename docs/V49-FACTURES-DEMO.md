# JARVIS Business V49 — première étape de facturation fictive

**Statut : expérimental, non émis, non utilisable pour facturer un client.**

## Périmètre réalisé

- Module indépendant `jarvis_v49_factures_demo.py` : aucun changement des sources V45 à V48 ni de leurs fichiers de données.
- Création d'une **copie de démonstration** depuis un **devis V48 brouillon non émis**. La confirmation humaine explicite `confirmation=True` est obligatoire.
- Validation et recalcul des montants via `jarvis_v48_pdf.prepare`. Les totaux éventuellement stockés dans le devis ne sont pas crus.
- Instantané figé des informations du devis, du client et de l'entreprise dans un registre SQLite **séparé**, obligatoirement nommé `factures-demo-v49.sqlite3`, situé dans un dossier préexistant choisi pour les tests. Un chemin symbolique est refusé pour éviter de rediriger le registre vers une autre base.
- Numérotation interne **fictive** `DEMO-FAC-AAAA-000001`, unique par année dans ce registre. Transaction SQLite `BEGIN IMMEDIATE` pour empêcher les doublons sous concurrence ; un même devis ne peut être converti deux fois.
- Consultation de la fiche, historique des règlements **simulés**, solde et état calculés. Confirmation humaine exigée pour chaque paiement ; pas de dépassement du solde.
- `preparer_avoir_fictif` ne fournit qu'un aperçu **non enregistré**, sans numéro ni émission d'avoir.

## Exécution limitée aux tests

Dans un environnement isolé contenant les dépendances V45–V48 :

```powershell
python -m pip install -r requirements-v45-test.txt
python -m unittest discover -s tests -v
```

Les dix tests supplémentaires sont dans `tests/test_v49.py`. Ils créent exclusivement une base temporaire et des coordonnées fictives, et couvrent calculs, instantanés, unicité, concurrence, persistance, paiements, refus des entrées invalides et projet d'avoir.

**Validation factuelle au moment de l'ajout :** dix tests V49 réussis dans un environnement Python local avec une doublure minimale du moteur V48 ; **pas encore de réexécution de la suite complète V45–V49 contre les vrais modules du dépôt sur Windows ou GitHub Actions**. Le rapport antérieur V48 indiquait 55 tests réussis ; ce résultat ne prouve pas la réussite sur V49.

## Ce qui n'existe pas encore

- Aucun PDF de facture V49 ; l'intégration visuelle dans le style V48 reste à développer et tester.
- Aucun bouton dans Brave, aucune API V49, aucun accès iPhone, aucun envoi, aucune émission fiscale, aucun avoir effectif.
- Pas de contrôle de conformité légale française ni de données réelles. La numérotation est uniquement un identifiant de simulation, **pas une numérotation de factures officielles**.
- Le registre SQLite V49 ne doit jamais être utilisé comme registre comptable ou de facturation réelle.

## Prochaines vérifications

1. Exécuter la suite complète V45–V49 sur Linux et Windows avec les modules réels.
2. Contrôler que la base temporaire V49 reste isolée de `JARVIS_V45_DATA_DIR` et des fichiers V48.
3. Développer un PDF V49 A4 distinct, marqué « DÉMONSTRATION — NON ÉMISE », avec des tests d'extraction et de pagination.
4. Ajouter ensuite une interface locale de consultation et de validation, sans émission ni envoi automatique.

## Étape PDF V49 (ajoutée)

Le module `jarvis_v49_pdf_demo.py` construit désormais **en mémoire uniquement** un PDF A4 de démonstration dans une palette proche de V48 (bleu foncé/turquoise). Il affiche obligatoirement « **DÉMONSTRATION — NON ÉMISE — NE PAS ENVOYER** », le numéro fictif, la source du devis, les lignes recalculées et le suivi fictif du solde.

Le rendu ne crée aucune facture, ne modifie aucun paiement et ne réalise aucun envoi. Un test `tests/test_v49_pdf.py` vérifie que le PDF reste en mémoire et que le registre fictif est inchangé. **Ces nouveaux tests doivent encore être exécutés avec les dépendances réelles du dépôt, notamment sous Windows.**
