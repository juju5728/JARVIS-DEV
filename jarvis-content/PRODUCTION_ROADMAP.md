# Incroyable Mais Vrai — Feuille de route de production

## Objectif
Maintenir un rythme de publication de **2 vidéos verticales par jour** :
- 08:00
- 20:00

Format cible : 9:16, narration française, sous-titres, accroche forte dans les premières secondes et appel à l'abonnement.

## Production terminée récemment
- [x] Foudre du Catatumbo — vidéo, narration et description préparées.

## Dossiers préparés
- [x] Pluie de poissons à Yoro — dossier éditorial créé : narration, sous-titres, timeline, 6 prompts visuels, description et hashtags. **La vidéo n'est pas encore rendue** : images, voix, montage et validation restent à faire.

## Prochain lot de production
1. Le lac qui change de couleur : le lac Hillier
2. Le désert qui fleurit après des années
3. Les pierres qui semblent marcher dans la Vallée de la Mort
4. L'île aux serpents au Brésil
5. La rivière bouillante d'Amazonie
6. Les aurores boréales vues depuis l'espace
7. La grotte des cristaux géants au Mexique
8. Le phénomène des vagues carrées
9. Les éclairs volcaniques

## Méthode de production
Pour chaque vidéo :
1. Vérifier les faits et sélectionner des sources fiables.
2. Écrire un script de 30 à 60 secondes avec un hook immédiat.
3. Prévoir au minimum 6 visuels adaptés à la narration.
4. Générer la narration et les sous-titres.
5. Assembler la vidéo en 1080x1920.
6. Préparer description et hashtags.
7. Enregistrer le statut dans le suivi de production.

## Indicateurs à suivre
Comparer régulièrement les vidéos selon :
- vues après 24 h et 72 h ;
- durée moyenne de visionnage / rétention ;
- abonnements générés ;
- likes, commentaires et partages ;
- sujet et accroche utilisés.

L'objectif est d'identifier les thèmes qui génèrent la meilleure rétention et d'orienter progressivement les prochains lots de production.

## Contrôle qualité automatisé

- [x] Tests unitaires du moteur de rendu ajoutés dans le dossier tests.
- [x] Vérification des six scènes, de la continuité, des chemins médias, des doublons visuels et des chevauchements SRT.
- [x] Validation des manifests et sous-titres réels de Yoro et Lake Hillier.
- [x] Workflow GitHub Actions ajouté sur la branche contenu.
- [x] Tests du moteur validés sur GitHub le 18 novembre 2026.

## Audit transversal des projets

Un nouvel outil, **jarvis-content/audit_projects.py**, contrôle en une commande tous les projets : timeline, six visuels présents, sous-titres, narration, audio et export MP4. Il ne lance aucun rendu et ne publie rien.

Guide d'utilisation : **jarvis-content/AUDIT_PRODUCTION.md**.

Commandes Windows depuis la racine du dépôt :

- py jarvis-content\audit_projects.py
- py jarvis-content\audit_projects.py --json
- py -m pytest tests/test_content_audit.py -q

Statuts : PREPARATION, BLOCKED, READY_TO_RENDER et EXPORTED. Un MP4 exporté doit encore être vérifié visuellement et validé par Julien.

Le contrôle automatisé valide les fichiers éditoriaux et le moteur, mais ne remplace pas le contrôle visuel du MP4 final. Les images, la narration audio et l'export restent à produire pour Yoro et Lake Hillier.
