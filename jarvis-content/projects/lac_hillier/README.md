# Lake Hillier — dossier de production

**Marque :** Incroyable Mais Vrai  
**Format :** vertical 9:16 — 1080 × 1920  
**Durée cible :** 38 secondes  
**Statut :** DRAFT — script, sous-titres, timeline et prompts préparés ; visuels, voix et montage à produire  
**Publication :** validation humaine obligatoire

## Angle éditorial

Lake Hillier, en Australie-Occidentale, était célèbre pour son eau rose bonbon. Après un épisode de fortes pluies en 2022, sa salinité a été diluée et sa couleur s'est fortement atténuée. Les informations officielles du tourisme d'Australie-Occidentale, révisées en avril 2026, précisent que le lac n'a plus sa teinte rose bonbon et que le retour de cette couleur dépend de l'évolution naturelle du milieu.

L'angle de la vidéo est donc : **le lac rose qui a perdu sa couleur**. Ne pas utiliser une ancienne photographie rose comme si elle montrait son apparence actuelle.

## Accroche

« Imagine un lac rose bonbon… qui a perdu sa couleur. »

## Faits à respecter

- Lake Hillier se trouve sur Middle Island, dans l'archipel de la Recherche, au large de l'Australie-Occidentale.
- Une étude publiée en 2022 a identifié une communauté microbienne variée : bactéries, archées et algues, dont plusieurs organismes producteurs de pigments.
- L'étude décrit une communauté de producteurs de pigments ; ne pas réduire l'explication à une seule algue ni présenter le mécanisme comme entièrement élucidé.
- Selon ABC News, un épisode majeur de pluies en 2022 a dilué la salinité du lac et contribué à sa décoloration.
- En février 2025, ABC News rapportait que le lac était toujours décoloré.
- La page officielle de Tourism Western Australia, révisée en avril 2026, indique que Lake Hillier n'a plus son rose bonbon et que sa couleur varie naturellement.
- L'évaporation pourrait faire remonter la salinité et favoriser le retour des organismes pigmentés, mais aucune date de retour ne peut être annoncée.

## Consignes visuelles

- Prévoir **6 images distinctes** en 9:16.
- Toutes les images générées sont des illustrations, pas des photographies d'archives.
- Pour l'image du lac rose, ajouter au montage une mention explicite comme « AUTREFOIS » ou « SON APPARENCE HISTORIQUE ».
- Pour le lac décoloré, écrire « APRÈS LES PLUIES DE 2022 » ; ne pas prétendre qu'une image générée est une photo actuelle.
- Montrer les microbes comme une visualisation scientifique illustrative, pas comme une photographie au microscope.
- Aucun texte généré dans les images : les titres et sous-titres seront ajoutés au montage.
- Ne pas montrer le lac redevenu rose ni annoncer une date de retour.

## Pipeline restant

1. Générer les 6 images décrites dans `images.txt` et les enregistrer dans `assets/images/` avec les noms indiqués.
2. Générer la narration française avec la voix habituelle du projet : `fr-FR-DeniseNeural`, débit `+5%`.
3. Vérifier les sous-titres et la timeline.
4. Réutiliser le moteur de rendu de `pluie_poissons_yoro/render_video.py` avec `--project .`.
5. Exporter le MP4 en 1080 × 1920, 30 images/s.
6. Contrôler le rendu sur mobile et faire valider avant toute publication.

## Sources

1. **Tourism Western Australia — Pink and Rainbow Lakes of Western Australia.** Page officielle révisée en avril 2026 ; précise que Lake Hillier n'a plus son rose bonbon et que la couleur dépend des conditions naturelles.  
   https://www.westernaustralia.com/uk/plan-my-trip/planning-tools/travel-stories/the-amazing-pink-lakes-of-western-australia
2. **ABC News — « WA's Lake Hillier loses iconic pink colour, but there is strong hope for its recovery » (2 février 2025).** Décrit la décoloration après les pluies de 2022, la dilution de la salinité et l'incertitude sur le retour du rose.  
   https://www.abc.net.au/news/2025-02-02/lake-hillier-esperance-pink-colour-diluted-environment-change/104868956
3. **Sierra et al., Environmental Microbiome (21 décembre 2022) — « Microbiome and metagenomic analysis of Lake Hillier Australia reveals pigment-rich polyextremophiles and wide-ranging metabolic adaptations ».** Étude scientifique sur la communauté de microbes pigmentés du lac.  
   https://link.springer.com/article/10.1186/s40793-022-00455-9

**Vérification documentaire : 18 novembre 2026.**
