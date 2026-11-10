from pathlib import Path
import subprocess

# ============================================================
# JARVIS CONTENT - PROJET POULPE
# VERSION 2 : MOUVEMENTS ET ZOOM
# ============================================================

PROJECT = Path(__file__).resolve().parent
IMAGES = PROJECT / "assets" / "images"
OUTPUT = PROJECT / "output"
OUTPUT.mkdir(exist_ok=True)

FFMPEG = Path(
    r"C:\Users\galli\Desktop\ffmpeg-9.0.2-essentials_build\bin\ffmpeg.exe"
)

# Image + durée de chaque scène
scenes = [
    ("Poulpe majestueux dans les profondeurs-1.png", 6),
    ("Poulpe aux trois cœurs lumineux-2.png", 7),
    ("Poulpe abyssal aux veines bleues-3.png", 6),
    ("Poulpe et bocal sous-marin-4.png", 8),
    ("Poulpe camouflé sur le récif corallien-5.png", 8),
    ("Poulpe abyssal aux tentacules lumineux-6.png", 6),
]

# Vérifications
if not FFMPEG.exists():
    raise FileNotFoundError(f"FFmpeg introuvable : {FFMPEG}")

for filename, _ in scenes:
    if not (IMAGES / filename).exists():
        raise FileNotFoundError(f"Image introuvable : {IMAGES / filename}")

output_file = OUTPUT / "poulpe_v2_mouvement.mp4"

# ------------------------------------------------------------
# Création d'une vidéo pour chaque image avec un zoom progressif
# ------------------------------------------------------------

scene_videos = []

print("=" * 60)
print("JARVIS CONTENT - CRÉATION VIDÉO AVEC MOUVEMENTS")
print("=" * 60)

for index, (filename, duration) in enumerate(scenes, start=1):
    image_path = IMAGES / filename
    scene_file = OUTPUT / f"scene_{index:02d}.mp4"
    scene_videos.append(scene_file)

    frames = duration * 30

    # Zoom progressif léger : de 1.00 à environ 1.08
    zoom_filter = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,"
        f"zoompan=z='min(zoom+0.0015,1.08)':"
        f"d={frames}:s=1080x1920:fps=30,"
        f"format=yuv420p"
    )

    command = [
        str(FFMPEG),
        "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-vf", zoom_filter,
        "-frames:v", str(frames),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        str(scene_file),
    ]

    print(f"Création scène {index}/6 : {filename}")
    result = subprocess.run(command)

    if result.returncode != 0:
        raise RuntimeError(f"Erreur lors de la création de la scène {index}")

# ------------------------------------------------------------
# Assemblage des 6 scènes
# ------------------------------------------------------------

concat_file = OUTPUT / "scenes.txt"

with concat_file.open("w", encoding="utf-8") as f:
    for scene_file in scene_videos:
        f.write(f"file '{scene_file.resolve().as_posix()}'\n")

command = [
    str(FFMPEG),
    "-y",
    "-f", "concat",
    "-safe", "0",
    "-i", str(concat_file),
    "-c", "copy",
    "-movflags", "+faststart",
    str(output_file),
]

print()
print("Assemblage final des scènes...")

result = subprocess.run(command)

if result.returncode != 0:
    raise RuntimeError("Erreur lors de l'assemblage final.")

print()
print("=" * 60)
print("VIDÉO V2 CRÉÉE AVEC SUCCÈS !")
print(f"Fichier : {output_file}")
print("=" * 60)