# JARVIS Content — guide de rendu local

Ce moteur prépare un MP4, mais **ne publie jamais**. La validation humaine reste obligatoire.

## Prérequis Windows

- Python 3.12
- FFmpeg installé et accessible dans le `PATH` (commande `ffmpeg -version`)
- Edge TTS : `py -m pip install edge-tts`
- Six images distinctes dans le dossier `assets/images/` de chaque projet

## Noms des six images

Les noms exacts et les prompts sont dans `images.txt` pour chaque projet. Ne pas renommer les fichiers sans modifier aussi `timeline.json`.

- Yoro : `jarvis-content/projects/pluie_poissons_yoro/assets/images/`
- Lake Hillier : `jarvis-content/projects/lac_hillier/assets/images/`

Les images sont des illustrations générées : ne pas les présenter comme des photographies d'archives ou comme des preuves.

## Générer la narration et rendre Yoro

Depuis la racine du dépôt :

```powershell
py -m pip install edge-tts
py .\jarvis-content\projects\pluie_poissons_yoro\render_video.py --project .\jarvis-content\projects\pluie_poissons_yoro --generate-voice
```

Le fichier attendu est :

`jarvis-content/projects/pluie_poissons_yoro/exports/pluie_poissons_yoro_final.mp4`

## Rendre Lake Hillier avec le même moteur

```powershell
py .\jarvis-content\projects\pluie_poissons_yoro\render_video.py --project .\jarvis-content\projects\lac_hillier --generate-voice
```

Le fichier attendu est :

`jarvis-content/projects/lac_hillier/exports/lac_hillier_final.mp4`

Le nom de sortie est maintenant calculé à partir du nom du dossier projet. Cela évite que le rendu de Lake Hillier écrase ou réutilise le nom de sortie de Yoro.

## Vérifier avant rendu

Pour vérifier la timeline, les sous-titres, les six images et l'audio sans encoder :

```powershell
py .\jarvis-content\projects\pluie_poissons_yoro\render_video.py --project .\jarvis-content\projects\pluie_poissons_yoro --check-only
py .\jarvis-content\projects\pluie_poissons_yoro\render_video.py --project .\jarvis-content\projects\lac_hillier --check-only
```

Audit global des projets :

```powershell
py .\jarvis-content\audit_projects.py
py .\jarvis-content\audit_projects.py --json
```

## Lancer tous les projets en une commande

Depuis la racine du dépôt, pour générer les voix manquantes puis rendre chaque projet possédant une timeline :

```powershell
py .\\jarvis-content\\render_all_projects.py --generate-voice
```

Pour vérifier les projets et générer les voix sans encoder les MP4 :

```powershell
py .\\jarvis-content\\render_all_projects.py --generate-voice --check-only
```

Le traitement continue après l'échec d'un projet afin de produire un bilan de tout le lot. Ajoute `--stop-on-error` pour interrompre au premier échec. Le script ne publie jamais.

## Contrôle obligatoire après rendu

- Vérifier que le MP4 existe et se lit du début à la fin.
- Vérifier le format vertical 1080 × 1920, 30 images/s.
- Écouter la narration et vérifier la synchronisation des sous-titres.
- Contrôler chaque scène et les mentions nécessaires (notamment « AUTREFOIS » pour l'ancien Lake Hillier rose).
- Visionner sur mobile.
- Faire valider humainement avant toute publication.

Le moteur ne remplace pas cette validation et ne publie pas sur TikTok, YouTube ou Instagram.
