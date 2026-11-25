# INCROYABLE MAIS VRAI — Tour Eiffel
## Pack de production V1

**Format :** vertical 9:16 — 1080 × 1920 — 30 fps  
**Durée cible :** 42 secondes  
**Voix :** fr-FR-DeniseNeural, débit +5 %  
**Style :** documentaire spectaculaire, rythme rapide, sans visage ni voix humaine filmée  
**Statut :** script et plan de montage prêts ; médias à générer/collecter et rendu MP4 à effectuer.

## Angle éditorial
La tour Eiffel devait initialement être temporaire. Elle a été sauvée par la science et les transmissions radio. Cet angle raconte une histoire avec une révélation finale, plutôt qu'une simple liste de chiffres.

## Script voix off (≈ 42 s)

« Et si le monument le plus célèbre de Paris avait dû disparaître après seulement vingt ans ?

En 1889, la tour Eiffel est construite pour l’Exposition universelle. Un chantier colossal : 18 038 pièces métalliques et près de deux millions et demi de rivets.

Mais voici le plus incroyable : elle n’était pas destinée à rester éternellement. La concession accordée à Gustave Eiffel était limitée dans le temps, et la tour devait initialement être démontée au bout de vingt ans.

Alors comment a-t-elle survécu ?

Gustave Eiffel lui trouve une utilité scientifique : les expériences, puis les transmissions radio, rendent cette immense structure précieuse.

Aujourd’hui, elle mesure 330 mètres. Ce qui devait être provisoire est devenu éternel… ou presque ! »

## Découpage — 6 visuels minimum

| Plan | Temps | Visuel / prompt de génération | Texte écran |
|---|---:|---|---|
| 1 | 0–6 s | Vue cinématographique de la tour Eiffel à Paris au crépuscule, légère brume, caméra en contre-plongée, réalisme historique, vertical 9:16 | « Elle devait disparaître… » |
| 2 | 6–13 s | Paris 1889, chantier de la tour Eiffel en construction, ouvriers minuscules à côté de la charpente métallique, photographie d'archive reconstituée, sépia réaliste | « 1889 — Exposition universelle » |
| 3 | 13–19 s | Macro cinématographique de rivets et poutres métalliques assemblés, étincelles de forge, détails industriels réalistes | « 18 038 pièces • 2,5 millions de rivets » |
| 4 | 19–26 s | Illustration historique de la tour Eiffel isolée dans le Paris de la Belle Époque, calendrier ancien évoquant le passage des années, ambiance dramatique | « Prévue pour 20 ans » |
| 5 | 26–34 s | Reconstitution d'un laboratoire scientifique de la fin du XIXe siècle, antenne radio ancienne, appareils de télégraphie sans fil, lueur électrique, sans personne identifiable | « La science l’a sauvée » |
| 6 | 34–42 s | Tour Eiffel actuelle de nuit, scintillement lumineux, travelling ascendant vers le sommet, rendu photoréaliste spectaculaire | « 330 mètres aujourd’hui » |

**Règles visuelles :** 6 plans distincts, pas de collage, pas de texte généré dans les images, pas de logo tiers. Ajouter les textes en postproduction. Conserver une cohérence de colorimétrie et des mouvements lents (zoom/pan) pour éviter les images statiques.

## Sous-titres SRT

```srt
1
00:00:00,000 --> 00:00:06,000
Et si le monument le plus célèbre de Paris
avait dû disparaître après seulement vingt ans ?

2
00:00:06,000 --> 00:00:13,000
En 1889, la tour Eiffel est construite
pour l’Exposition universelle.

3
00:00:13,000 --> 00:00:19,000
18 038 pièces métalliques
et près de 2,5 millions de rivets.

4
00:00:19,000 --> 00:00:26,000
Elle n’était pas destinée à rester éternellement.
Elle devait être démontée au bout de vingt ans.

5
00:00:26,000 --> 00:00:34,000
Gustave Eiffel lui trouve une utilité scientifique :
les expériences, puis la radio, la sauvent.

6
00:00:34,000 --> 00:00:42,000
Aujourd’hui, elle mesure 330 mètres.
Ce qui devait être provisoire est devenu éternel… ou presque !
```

## Montage FFmpeg — paramètres
- Canvas : 1080×1920, SAR 1:1, 30 fps.
- 6 plans de 6 à 8 secondes, transitions fondues courtes.
- Voix off au premier plan ; musique instrumentale discrète en fond, ducking sous la narration.
- Sous-titres incrustés, police sans-serif grasse, blanc avec contour sombre, zone de sécurité centrale.
- Export MP4 H.264, AAC 192 kb/s, pixel format yuv420p, faststart.
- Contrôle final : durée, synchronisation voix/sous-titres, lisibilité mobile, absence de watermark.

## Publication

**Titre :** La tour Eiffel devait disparaître après 20 ans 😳  
**Description :** Construite pour l’Exposition universelle de 1889, la tour Eiffel n’était pas censée durer éternellement. Ce sont notamment les expériences scientifiques et la radio qui ont contribué à la sauver.  
**Hashtags :** #IncroyableMaisVrai #TourEiffel #Histoire #Anecdote #Paris #CultureGenerale #LeSaviezVous  
**Accroche miniature :** « ELLE DEVAIT DISPARAÎTRE ! »

## Vérification factuelle et sources
- Site officiel de la tour Eiffel — histoire, construction et chiffres clés : https://www.toureiffel.paris/fr/le-monument/histoire
- Site officiel — hauteur actuelle (330 m), 18 038 pièces, 2 500 000 rivets : https://www.toureiffel.paris/fr/le-monument/chiffres-cle
- Site officiel — 20 ans de concession initiale et utilité scientifique/radio : https://www.toureiffel.paris/fr/le-monument/chiffres-cle
- Archives nationales — Gustave Eiffel et les recherches scientifiques : https://www.archives-nationales.culture.gouv.fr/dossiers-thematiques/gustave-eiffel-lhomme-de-fer

**Précision éditoriale :** la formule « devait être démontée au bout de vingt ans » simplifie la concession initiale et son échéance. La tour a été conservée notamment grâce à ses usages scientifiques et radiotélégraphiques. Ne pas présenter le démontage comme une décision automatique déjà programmée à une date certaine.
