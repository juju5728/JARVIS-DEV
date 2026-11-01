# JARVIS Business V47 — fiches clients fictives

**Statut : prototype local en PR brouillon, non fusionné.** Le fichier d'entrée reste `jarvis-business-v46-mobile.py` sur la branche `dev/business-v47-fiches-clients`. L'interface affiche V47 mais la base, les brouillons et l'API de calcul sont ceux de la démonstration V46.

## Ce qui est disponible

- Créer un client fictif (nom, téléphone, adresse), puis le sélectionner pour un devis brouillon.
- Afficher ses coordonnées et jusqu'à 50 références de brouillons enregistrés, filtrées par `client_id`.
- Modifier ses coordonnées après avoir chargé explicitement la fiche. L'identifiant reste inchangé et les brouillons ne sont ni renommés ni supprimés.
- Refuser les modifications si la fiche a changé dans un autre onglet depuis le chargement : recharger les coordonnées avant de réessayer.
- Refuser les modifications sans clé de session dans l'en-tête `X-Jarvis-Key`. La clé n'est pas incluse dans l'URL.

## Essai manuel sur Windows (données fictives uniquement)

1. Sur la branche V47, mettre à jour le dépôt dans GitHub Desktop. **Ne pas écraser les données du dossier JARVIS original.**
2. Utiliser une base de démonstration existante et isolée. Ne pas pointer `JARVIS_V45_DATA_DIR` vers un dossier de clients réels.
3. Dans un terminal ouvert à la racine du dépôt, lancer `python jarvis-business-v46-mobile.py`.
4. Ouvrir `http://127.0.0.1:8770/`, saisir la clé affichée dans le terminal.
5. Sélectionner un client fictif, ouvrir **Modifier le client sélectionné**, puis **Charger les coordonnées**.
6. Changer le téléphone ou l'adresse, enregistrer, puis vérifier la fiche. Fermer et relancer le serveur pour confirmer la persistance.
7. Si deux onglets chargent la même fiche, modifier dans le premier : l'enregistrement depuis le second doit être refusé jusqu'au rechargement.

## Tests automatiques Windows / Linux

La CI GitHub Actions exécute sur Ubuntu et Windows :

```sh
python -m pip install -r requirements-v45-test.txt
python -m unittest discover -s tests -v
```

Les tests V47 vérifient l'édition, l'isolation des clients, l'historique, les validations, le refus d'écrasement d'une fiche obsolète et la protection de l'API. Les tests V45/V46 sont exécutés dans la même suite.

## Limites de sécurité et de conformité

- Serveur HTTP **non chiffré**, lié uniquement à `127.0.0.1`. Pas d'accès distant ni iPhone ; ne jamais exposer le port 8770 à Internet.
- Aucun envoi d'e-mail ni émission de facture légale. PDF et devis sont des brouillons de démonstration.
- Ne pas saisir de coordonnées personnelles réelles dans ce prototype.
- Le choix du client et l'édition sont des opérations distinctes : charger les coordonnées après avoir sélectionné le client.
- PR en brouillon : une validation humaine et des essais sur PC restent nécessaires avant toute intégration.
