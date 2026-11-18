# Rendu vidéo — Lake Hillier

Ce projet réutilise le moteur commun de rendu situé dans :
`../pluie_poissons_yoro/render_video.py`

## Arborescence attendue

```text
lac_hillier/
├── README.md
├── README_RENDER.md
├── narration.txt
├── subtitles.srt
├── timeline.json
├── images.txt
├── publication.txt
├── assets/
│   ├── narration.mp3
│   └── images/
│       ├── lac_rose_historique_01.png
│       ├── middle_island_02.png
│       ├── microbes_pigments_03.png
│       ├── pluies_2022_04.png
│       ├── lac_decolore_05.png
│       └── retour_incertain_06.png
└── exports/
```

## Commandes Windows

Depuis ce dossier :

```powershell
# Vérifier timeline, sous-titres et ressources
py ..\pluie_poissons_yoro\render_video.py --project . --check-only

# Générer la narration et produire le MP4
py ..\pluie_poissons_yoro\render_video.py --project . --generate-voice --output exports\lac_hillier_final.mp4
```

Prérequis : Python 3.10+, FFmpeg avec H.264/AAC et le filtre subtitles/libass, ainsi que edge-tts pour la génération vocale.

Les six images et le fichier audio doivent être présents avant le rendu. Le script ne publie jamais la vidéo ; la validation humaine reste obligatoire.
