#!/usr/bin/env python3
"""Render the Yoro project as a vertical MP4 with FFmpeg.

Expected layout:
  timeline.json
  narration.txt
  subtitles.srt
  assets/images/*.png
  assets/narration.mp3

The script never publishes anything. Human approval remains mandatory.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PureWindowsPath
from typing import Any

FPS = 30
VOICE = "fr-FR-DeniseNeural"
RATE = "+5%"
TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})$")


def seconds_from_srt(value: str) -> float:
    match = TIME_RE.match(value.strip())
    if not match:
        raise ValueError(f"Horodatage SRT invalide : {value!r}")
    hours, minutes, seconds, millis = map(int, match.groups())
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def validate_srt(path: Path, duration: float) -> list[str]:
    errors: list[str] = []
    if not path.is_file():
        return [f"Sous-titres introuvables : {path}"]

    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as exc:
        return [f"Lecture des sous-titres impossible : {exc}"]

    cues: list[tuple[float, float]] = []
    for line_number, line in enumerate(lines, 1):
        if "-->" not in line:
            continue
        parts = [part.strip() for part in line.split("-->")]
        if len(parts) != 2:
            errors.append(f"Ligne SRT {line_number} : séparation temporelle invalide.")
            continue
        try:
            start, end = (seconds_from_srt(part) for part in parts)
        except ValueError as exc:
            errors.append(f"Ligne SRT {line_number} : {exc}")
            continue
        if end <= start:
            errors.append(f"Ligne SRT {line_number} : la fin doit suivre le début.")
        if end > duration + 0.05:
            errors.append(f"Ligne SRT {line_number} : le sous-titre dépasse la durée vidéo.")
        if cues:
            previous_start, previous_end = cues[-1]
            if start < previous_start:
                errors.append("Les sous-titres ne sont pas dans l'ordre chronologique.")
            if start < previous_end - 0.001:
                errors.append(f"Ligne SRT {line_number} : chevauchement avec le sous-titre précédent.")
        cues.append((start, end))

    if not cues:
        errors.append("Aucun sous-titre horodaté trouvé.")
    return errors


def validate_timeline(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["La timeline doit être un objet JSON."]

    video_format = data.get("format")
    if not isinstance(video_format, dict):
        errors.append("Les paramètres du format vidéo sont absents ou invalides.")
    else:
        if video_format.get("width") != 1080 or video_format.get("height") != 1920:
            errors.append("Le format doit être 1080 × 1920.")
        if video_format.get("fps") != FPS:
            errors.append(f"La cadence doit être de {FPS} images/s.")

    scenes = data.get("timeline")
    if not isinstance(scenes, list) or len(scenes) != 6:
        errors.append("Le projet doit contenir exactement 6 scènes.")
        return errors

    cursor = 0.0
    seen_media: set[str] = set()
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            errors.append(f"Scène {index} : entrée invalide.")
            continue

        if type(scene.get("index")) is not int or scene.get("index") != index:
            errors.append(f"Scène {index} : index attendu {index}.")

        start_value = scene.get("start_s")
        end_value = scene.get("end_s")
        duration_value = scene.get("duration_s")
        values = (start_value, end_value, duration_value)
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            for value in values
        ):
            errors.append(f"Scène {index} : horaires ou durée manquants/invalides.")
        else:
            start_number, end_number, duration_number = map(float, values)
            if start_number < 0:
                errors.append(f"Scène {index} : le début ne peut pas être négatif.")
            if abs(start_number - cursor) > 0.001:
                errors.append(f"Scène {index} : rupture ou chevauchement dans la timeline.")
            if end_number <= start_number or duration_number <= 0:
                errors.append(f"Scène {index} : durée non positive.")
            if abs((end_number - start_number) - duration_number) > 0.001:
                errors.append(f"Scène {index} : durée incohérente.")
            cursor = end_number

        raw_media = scene.get("media")
        if not isinstance(raw_media, str) or not raw_media.strip():
            errors.append(f"Scène {index} : chemin média manquant.")
        else:
            media = Path(raw_media)
            windows_media = PureWindowsPath(raw_media)
            if (
                media.is_absolute()
                or windows_media.is_absolute()
                or bool(windows_media.drive)
                or ".." in media.parts
                or ".." in windows_media.parts
            ):
                errors.append(f"Scène {index} : chemin média non sûr.")
            elif windows_media.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
                errors.append(f"Scène {index} : format d'image non pris en charge.")
            else:
                normalized_media = raw_media.replace("\\", "/").casefold()
                if normalized_media in seen_media:
                    errors.append(f"Scène {index} : le visuel est déjà utilisé dans une autre scène.")
                seen_media.add(normalized_media)

    declared_duration = data.get("duration_s")
    if (
        isinstance(declared_duration, bool)
        or not isinstance(declared_duration, (int, float))
        or not math.isfinite(float(declared_duration))
        or abs(float(declared_duration) - cursor) > 0.001
    ):
        errors.append("La durée totale déclarée ne correspond pas à la timeline.")
    if data.get("approval_required") is not True:
        errors.append("La validation humaine doit rester obligatoire.")
    return errors


def run(command: list[str], cwd: Path | None = None) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def find_ffmpeg(explicit: str | None) -> str:
    candidate = explicit or shutil.which("ffmpeg")
    if candidate and Path(candidate).is_file():
        return str(Path(candidate))
    if candidate and shutil.which(candidate):
        return candidate
    raise RuntimeError(
        "FFmpeg est introuvable. Ajoute-le au PATH ou indique son chemin avec --ffmpeg."
    )


def generate_voice(project: Path, audio_path: Path) -> None:
    edge_tts = shutil.which("edge-tts")
    if not edge_tts:
        raise RuntimeError("edge-tts est introuvable. Installe-le avec : pip install edge-tts")
    narration_path = project / "narration.txt"
    narration = narration_path.read_text(encoding="utf-8").strip()
    if not narration:
        raise RuntimeError("narration.txt est vide.")
    audio_path.parent.mkdir(parents=True, exist_ok=True)
    run([
        edge_tts, "--voice", VOICE, "--rate", RATE,
        "--text", narration, "--write-media", str(audio_path)
    ])


def is_nonempty_file(path: Path) -> bool:
    """Return True only for a readable regular file with at least one byte."""
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def validate_project_assets(
    project: Path, scenes: list[dict[str, Any]], audio_path: Path
) -> tuple[list[Path], list[str]]:
    """Validate that every scene image and the narration audio exists and is non-empty.

    Image paths must resolve inside the project directory, including when symlinks
    are present. An explicitly supplied audio path may live outside the project.
    """
    errors: list[str] = []
    image_paths: list[Path] = []
    project_root = project.resolve()

    if not isinstance(scenes, list):
        scenes = []
        errors.append("La liste des scènes est invalide.")

    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            continue
        raw_media = scene.get("media")
        if not isinstance(raw_media, str) or not raw_media.strip():
            errors.append(f"Visuel scène {index} : chemin média absent.")
            continue

        media = Path(raw_media)
        windows_media = PureWindowsPath(raw_media)
        if (
            media.is_absolute()
            or windows_media.is_absolute()
            or windows_media.drive
            or ".." in media.parts
            or ".." in windows_media.parts
        ):
            errors.append(f"Visuel scène {index} : chemin média non sûr.")
            continue

        image_path = (project_root / media).resolve()
        try:
            image_path.relative_to(project_root)
        except ValueError:
            errors.append(f"Visuel scène {index} : le chemin sort du dossier projet.")
            continue

        if not image_path.is_file():
            errors.append(f"Visuel scène {index} manquant : {image_path}")
        elif not is_nonempty_file(image_path):
            errors.append(f"Visuel scène {index} vide : {image_path}")
        else:
            image_paths.append(image_path)

    if not audio_path.is_file():
        errors.append(f"Audio de narration manquant : {audio_path}")
    elif not is_nonempty_file(audio_path):
        errors.append(f"Audio de narration vide : {audio_path}")

    return image_paths, errors


def default_output_path(project: Path, explicit_output: Path | None = None) -> Path:
    """Return a project-specific MP4 path unless the caller supplied one."""
    return (explicit_output or project / "exports" / f"{project.name}_final.mp4").resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--ffmpeg", help="Chemin complet vers ffmpeg.exe si absent du PATH.")
    parser.add_argument("--audio", type=Path, help="Fichier audio MP3 à utiliser.")
    parser.add_argument("--output", type=Path, help="Chemin du MP4 final.")
    parser.add_argument("--generate-voice", action="store_true",
                        help="Générer narration.mp3 avec edge-tts si nécessaire.")
    parser.add_argument("--check-only", action="store_true",
                        help="Vérifier timeline, sous-titres et ressources sans encoder.")
    args = parser.parse_args()

    project = args.project.resolve()
    timeline_path = project / "timeline.json"
    subtitles_path = project / "subtitles.srt"
    audio_path = (args.audio or project / "assets" / "narration.mp3").resolve()
    output_path = default_output_path(project, args.output)

    if not timeline_path.is_file():
        print(f"ERREUR : timeline.json introuvable dans {project}", file=sys.stderr)
        return 2

    try:
        data = json.loads(timeline_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f"ERREUR : timeline.json illisible : {exc}", file=sys.stderr)
        return 2

    errors = validate_timeline(data)
    duration_value = data.get("duration_s", 0) if isinstance(data, dict) else 0
    if (
        isinstance(duration_value, bool)
        or not isinstance(duration_value, (int, float))
        or not math.isfinite(float(duration_value))
    ):
        duration = 0.0
    else:
        duration = float(duration_value)
    errors.extend(validate_srt(subtitles_path, duration))

    if args.generate_voice and not is_nonempty_file(audio_path):
        try:
            generate_voice(project, audio_path)
        except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            errors.append(f"Génération de la narration impossible : {exc}")

    scenes = data.get("timeline", []) if isinstance(data, dict) else []
    image_paths, asset_errors = validate_project_assets(project, scenes, audio_path)
    errors.extend(asset_errors)

    if errors:
        print("VÉRIFICATION : ÉCHEC")
        for error in errors:
            print(f" - {error}")
        if args.check_only:
            print("\nAjoute les 6 images dans assets/images/ et la narration dans assets/narration.mp3.")
        return 2

    print("VÉRIFICATION : OK — 6 visuels, timeline continue, sous-titres et narration présents.")
    if args.check_only:
        return 0

    try:
        ffmpeg = find_ffmpeg(args.ffmpeg)
    except RuntimeError as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 2

    fps = int(data["format"]["fps"])
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="jarvis_yoro_") as temporary:
        work = Path(temporary)
        clip_paths: list[Path] = []

        for index, (scene, image_path) in enumerate(zip(data["timeline"], image_paths), 1):
            clip = work / f"scene_{index:02d}.mp4"
            frames = round(float(scene["duration_s"]) * fps)
            video_filter = (
                "scale=1080:1920:force_original_aspect_ratio=increase,"
                "crop=1080:1920,"
                "zoompan=z='min(zoom+0.00035,1.05)':"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d=1:s=1080x1920:fps={fps},setsar=1,format=yuv420p"
            )
            run([
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-loop", "1", "-framerate", str(fps), "-i", str(image_path),
                "-vf", video_filter, "-frames:v", str(frames),
                "-an", "-c:v", "libx264", "-preset", "medium",
                "-crf", "20", "-pix_fmt", "yuv420p", str(clip)
            ])
            clip_paths.append(clip)
            print(f"Scène {index}/6 encodée ({scene['duration_s']} s).")

        concat_file = work / "concat.txt"
        concat_file.write_text(
            "".join(f"file '{clip.name}'\n" for clip in clip_paths),
            encoding="utf-8"
        )
        silent_video = work / "video_sans_audio.mp4"
        run([
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c", "copy", str(silent_video)
        ], cwd=work)

        (work / "captions.srt").write_text(
            subtitles_path.read_text(encoding="utf-8-sig"), encoding="utf-8"
        )
        subtitle_filter = (
            "subtitles=captions.srt:"
            "force_style='FontName=Arial,FontSize=48,"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=140'"
        )
        run([
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(silent_video), "-i", str(audio_path),
            "-map", "0:v:0", "-map", "1:a:0",
            "-vf", subtitle_filter, "-af", "apad", "-t", str(duration),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(output_path)
        ], cwd=work)

    print(f"MP4 créé : {output_path}")
    print("Publication non effectuée : validation humaine obligatoire.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
