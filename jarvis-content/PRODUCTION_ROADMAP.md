# Incroyable Mais Vrai — Feuille de route de production

## Objectif
Maintenir un rythme de publication de **2 vidéos verticales par jour** :
- 08:00
- 20:00

Format cible : 9:16, narration française, sous-titres, accroche forte dans les premières secondes et appel à l'abonnement.

## Production terminée récemment
- [x] Foudre du Catatumbo — vidéo, narration et description préparées.

## Dossiers préparés
- [x] Pluie de poissons à Yoro — dossier éditorial complet : narration, sous-titres, timeline de 6 scènes, 6 prompts visuels, description et hashtags. **Rendu non effectué**.
- [x] Lake Hillier — dossier éditorial complet : narration, sous-titres, timeline de 6 scènes, 6 prompts visuels et publication. **Rendu non effectué**.

Pour ces deux dossiers, les images finales, les fichiers audio MP3, les exports MP4 et la validation humaine restent à faire.

## Prochain lot de production
1. Le désert qui fleurit après des années
2. Les pierres qui semblent marcher dans la Vallée de la Mort
3. L'île aux serpents au Brésil
4. La rivière bouillante d'Amazonie
5. Les aurores boréales vues depuis l'espace
6. La grotte des cristaux géants au Mexique
7. Le phénomène des vagues carrées
8. Les éclairs volcaniques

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
- [x] Tests du moteur de rendu vidéo.
- [x] Vérification des six scènes, de la continuité, des chemins médias, des doublons visuels et des chevauchements SRT.
- [x] Validation des manifests et sous-titres réels de Yoro et Lake Hillier.
- [x] Workflow GitHub Actions pour les tests et l'audit des projets.
- [x] 23 tests Python définis pour l'audit, le moteur de rendu et le rendu batch.
- [x] Contrôle du rendu : refus des images/audio vides, des chemins médias hors projet et des timelines JSON illisibles.
- [x] Rendu batch multi-projets avec génération vocale optionnelle, mode vérification et aucun mécanisme de publication.
- [ ] Résultat CI des derniers commits : non confirmé pendant cette session (aucun statut de contrôle n'a été renvoyé par GitHub).

## Audit transversal des projets
L'outil **jarvis-content/audit_projects.py** contrôle tous les dossiers : timeline, six visuels présents, sous-titres, narration, audio, moteur de rendu et export MP4. Il ne lance aucun rendu et ne publie rien.

Guide : **jarvis-content/AUDIT_PRODUCTION.md**.

Commandes Windows depuis la racine du dépôt :
- py jarvis-content\audit_projects.py
- py jarvis-content\audit_projects.py --json
- py jarvis-content\\render_all_projects.py --generate-voice
- py -m pytest -q jarvis-content/tests

Statuts : PREPARATION, BLOCKED, READY_TO_RENDER et EXPORTED. Un MP4 exporté doit encore être contrôlé visuellement et validé par Julien.

L'audit permet de voir clairement les ressources manquantes ; il ne remplace pas la génération des visuels et de la narration, le rendu MP4 ni la validation humaine.
