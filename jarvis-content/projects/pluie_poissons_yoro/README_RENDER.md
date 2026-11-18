# Rendu vidéo automatisé — La pluie de poissons de Yoro

Le script render_video.py transforme les six images du projet, la narration et les sous-titres en MP4 vertical 1080 × 1920 à 30 i/s.

## Arborescence attendue

```text
pluie_poissons_yoro/
├── timeline.json
├── narration.txt
├── subtitles.srt
├── render_video.py
├── assets/
│   ├── narration.mp3
│   └── images/
│       ├── yoro_apres_tempete_01.png
│       ├── yoro_paysage_02.png
│       ├── orage_tropical_03.png
│       ├── eaux_souterraines_04.png
│       ├── trombe_marine_05.png
│       └── yoro_mystere_06.png
└── exports/
```


## Prérequis

- FFmpeg avec les encodeurs H.264/AAC et le filtre subtitles (libass).
- Python 3.10 ou supérieur.
- edge-tts uniquement si la narration MP3 doit être générée par le script.

Installation facultative de la voix :

```powershell
py -m pip install edge-tts
```


## Commandes Windows

Depuis le dossier du projet :

```powershell
# Vérifier le projet sans lancer l'encodage
py render_video.py --check-only

# Générer la voix française habituelle si le MP3 n'existe pas, puis rendre le MP4
py render_video.py --generate-voice

# Si FFmpeg n'est pas dans le PATH
py render_video.py --ffmpeg "C:\chemin\vers\ffmpeg.exe" --generate-voice
```


Le MP4 est exporté dans exports/pluie_poissons_yoro_final.mp4.

## Contrôles et sécurité éditoriale

- Le script vérifie les six scènes, la continuité de la timeline, le format, les sous-titres et la présence des ressources.
- Chaque image est cadrée en 9:16 avec un léger mouvement de zoom.
- Les sous-titres sont incrustés et la piste audio est encodée en AAC.
- Le script ne publie jamais la vidéo et ne modifie pas le statut d'approbation.
- Les images doivent rester des illustrations clairement distinctes d'archives documentaires.


## Tests automatisés

Depuis la racine du dépôt, exécuter les tests de validation du moteur :

```powershell
py -m pytest tests/test_content_render_video.py -q
```

Ces tests couvrent notamment la continuité des six scènes, les chemins de médias, l'absence de visuels dupliqués, le chevauchement des sous-titres et l'obligation de validation humaine.
