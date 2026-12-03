"""JARVIS VIDEO RENDERER V1 — rendu local FFmpeg depuis une timeline JSON.

Le moteur prépare un MP4 vertical à partir d'images de scènes, d'une piste audio
optionnelle et d'un fichier SRT optionnel. Il ne publie jamais automatiquement.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path


WIDTH, HEIGHT, FPS = 1080, 1920, 30


def load_manifest(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("timeline"), list):
        raise ValueError("Timeline JSON invalide : champ timeline absent.")
    if not data["timeline"]:
        raise ValueError("La timeline ne contient aucune scène.")
    for index, scene in enumerate(data["timeline"], start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scène {index} invalide.")
        duration = scene.get("duration_s")
        media = scene.get("media")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
            raise ValueError(f"Durée invalide pour la scène {index}.")
        if not isinstance(media, str) or not media.strip():
            raise ValueError(f"Image manquante pour la scène {index} (media).")
    return data


def resolve_asset(project_dir: Path, value: str) -> Path:
    candidate = (project_dir / value).resolve()
    root = project_dir.resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("Un média doit rester dans le dossier du projet.")
    if not candidate.is_file():
        raise FileNotFoundError(f"Média introuvable : {candidate}")
    return candidate


def find_ffmpeg(explicit: str | None = None) -> str:
    if explicit:
        path = Path(explicit)
        if path.is_file():
            return str(path)
        found = shutil.which(explicit)
        if found:
            return found
        raise FileNotFoundError(f"FFmpeg introuvable : {explicit}")
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise FileNotFoundError(
        "FFmpeg introuvable. Ajoute ffmpeg au PATH ou utilise --ffmpeg chemin."
    )


def scene_filter(duration_s: float) -> str:
    frames = max(1, round(duration_s * FPS))
    return (
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        f"zoompan=z='min(zoom+0.0012,1.06)':d={frames}:"
        f"s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
    )


def render(
    manifest_path: Path,
    output_path: Path,
    *,
    project_dir: Path | None = None,
    ffmpeg: str | None = None,
    audio: Path | None = None,
    subtitles: Path | None = None,
    force: bool = False,
) -> Path:
    manifest_path = manifest_path.resolve()
    project_dir = (project_dir or manifest_path.parent).resolve()
    data = load_manifest(manifest_path)
    ffmpeg_bin = find_ffmpeg(ffmpeg)
    if output_path.exists() and not force:
        raise FileExistsError(f"Le fichier existe déjà (utilise --force) : {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    media = [resolve_asset(project_dir, scene["media"]) for scene in data["timeline"]]
    if audio is not None and not audio.is_file():
        raise FileNotFoundError(f"Piste audio introuvable : {audio}")
    if subtitles is not None and not subtitles.is_file():
        raise FileNotFoundError(f"Sous-titres introuvables : {subtitles}")

    with tempfile.TemporaryDirectory(prefix="jarvis-video-") as temp:
        temp_dir = Path(temp)
        scene_files = []
        for index, (scene, image) in enumerate(zip(data["timeline"], media), start=1):
            scene_file = temp_dir / f"scene_{index:03d}.mp4"
            command = [
                ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
                "-loop", "1", "-i", str(image),
                "-vf", scene_filter(float(scene["duration_s"])),
                "-frames:v", str(max(1, round(float(scene["duration_s"]) * FPS))),
                "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", str(FPS), str(scene_file),
            ]
            subprocess.run(command, check=True)
            scene_files.append(scene_file)

        concat = temp_dir / "concat.txt"
        concat.write_text(
            "".join(f"file '{item.as_posix()}'\n" for item in scene_files),
            encoding="utf-8",
        )
        silent_video = temp_dir / "video_sans_audio.mp4"
        subprocess.run([
            ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat),
            "-c", "copy", str(silent_video),
        ], check=True)

        command = [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y", "-i", str(silent_video)]
        if audio is not None:
            command += ["-i", str(audio)]
        if subtitles is not None:
            # SRT externe conservée à côté du MP4 pour éviter les chemins de filtre fragiles.
            pass
        command += ["-map", "0:v:0"]
        if audio is not None:
            command += ["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"]
        else:
            command += ["-an"]
        command += ["-c:v", "copy", "-movflags", "+faststart", str(output_path)]
        subprocess.run(command, check=True)

    if subtitles is not None:
        subtitle_output = output_path.with_suffix(".srt")
        shutil.copy2(subtitles, subtitle_output)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS VIDEO RENDERER V1")
    parser.add_argument("--manifest", required=True, help="Chemin du fichier timeline JSON")
    parser.add_argument("--output", required=True, help="Chemin du MP4 final")
    parser.add_argument("--project-dir", default="", help="Dossier racine des médias")
    parser.add_argument("--ffmpeg", default="", help="Chemin explicite vers FFmpeg")
    parser.add_argument("--audio", default="", help="MP3/WAV de narration optionnel")
    parser.add_argument("--subtitles", default="", help="Fichier SRT optionnel, copié à côté du MP4")
    parser.add_argument("--force", action="store_true", help="Autoriser le remplacement du MP4")
    args = parser.parse_args()
    render(
        Path(args.manifest), Path(args.output),
        project_dir=Path(args.project_dir) if args.project_dir else None,
        ffmpeg=args.ffmpeg or None,
        audio=Path(args.audio) if args.audio else None,
        subtitles=Path(args.subtitles) if args.subtitles else None,
        force=args.force,
    )
    print(f"Vidéo générée : {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
