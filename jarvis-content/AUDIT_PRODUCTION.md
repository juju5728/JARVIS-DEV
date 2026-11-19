# Audit de préparation des vidéos

Le script **audit_projects.py** contrôle tous les dossiers vidéo de JARVIS Content sans lancer FFmpeg et sans publier de contenu.

## Commandes Windows

Depuis la racine du dépôt :

```powershell
py jarvis-content\audit_projects.py
py jarvis-content\audit_projects.py --json
py jarvis-content\audit_projects.py --strict
```

## Contrôles effectués

- Timeline JSON lisible, six scènes distinctes et continues.
- Format vertical 1080 × 1920 à 30 images/s.
- Six chemins d'images distincts, sûrs et présents.
- Sous-titres SRT valides, ordonnés, sans chevauchement et dans la durée.
- Texte de narration et fichier audio MP3 présents.
- Moteur de rendu local ou moteur commun Yoro présent.
- Présence d'un MP4 final non vide.

## Statuts

| Statut | Signification |
|---|---|
| PREPARATION | Le dossier éditorial existe, mais la timeline n'est pas encore créée. |
| BLOCKED | Une erreur ou une ressource nécessaire empêche le rendu. |
| READY_TO_RENDER | Les ressources et validations de structure sont présentes. |
| EXPORTED | Un MP4 non vide existe ; le contrôle visuel et l'approbation humaine restent obligatoires. |

Le script est volontairement en lecture seule : il ne génère pas les images, ne crée pas la narration, ne lance pas le rendu et ne publie jamais. L'option --strict renvoie un code de sortie non nul dès qu'un dossier reste en préparation ou bloqué, ou si aucun projet n'est détecté.

## Tests

```powershell
py -m pytest tests/test_content_audit.py -q
```
