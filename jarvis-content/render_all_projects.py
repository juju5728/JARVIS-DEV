#!/usr/bin/env python3
"""Render every JARVIS Content project that has a timeline.

This batch runner only creates local MP4 files. It never publishes content.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def discover_projects(projects_dir: Path) -> list[Path]:
    """Return project folders with a timeline, in deterministic order."""
    if not projects_dir.is_dir():
        raise FileNotFoundError(f"Dossier projets introuvable : {projects_dir}")
    return sorted(
        path for path in projects_dir.iterdir()
        if path.is_dir() and (path / "timeline.json").is_file()
    )


def build_command(
    renderer: Path,
    project: Path,
    ffmpeg: str | None = None,
    generate_voice: bool = False,
    check_only: bool = False,
) -> list[str]:
    command = [sys.executable, str(renderer), "--project", str(project)]
    if ffmpeg:
        command.extend(["--ffmpeg", ffmpeg])
    if generate_voice:
        command.append("--generate-voice")
    if check_only:
        command.append("--check-only")
    return command


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--projects-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "projects",
        help="Dossier contenant les projets vidéo.",
    )
    parser.add_argument("--ffmpeg", help="Chemin complet vers ffmpeg.exe si absent du PATH.")
    parser.add_argument(
        "--generate-voice",
        action="store_true",
        help="Créer la narration MP3 avec Edge TTS si elle manque ou est vide.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Vérifier les ressources sans encoder les MP4.",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Arrêter après le premier projet en échec.",
    )
    args = parser.parse_args()

    projects_dir = args.projects_dir.resolve()
    try:
        projects = discover_projects(projects_dir)
    except OSError as exc:
        parser.error(str(exc))

    if not projects:
        print(f"Aucun projet avec timeline détecté dans : {projects_dir}")
        return 1

    renderer = projects_dir / "pluie_poissons_yoro" / "render_video.py"
    if not renderer.is_file():
        print(f"Moteur de rendu introuvable : {renderer}", file=sys.stderr)
        return 2

    results: list[tuple[str, int]] = []
    for index, project in enumerate(projects, 1):
        print(f"\n[{index}/{len(projects)}] {project.name}", flush=True)
        command = build_command(
            renderer,
            project,
            ffmpeg=args.ffmpeg,
            generate_voice=args.generate_voice,
            check_only=args.check_only,
        )
        completed = subprocess.run(command, check=False)
        results.append((project.name, completed.returncode))
        print(
            f"Résultat {project.name} : "
            f"{'OK' if completed.returncode == 0 else f'ÉCHEC ({completed.returncode})'}",
            flush=True,
        )
        if completed.returncode != 0 and args.stop_on_error:
            break

    failed = [(name, code) for name, code in results if code != 0]
    print("\nJARVIS CONTENT — BILAN DU LOT")
    for name, code in results:
        print(f"- {name} : {'OK' if code == 0 else f'ÉCHEC ({code})'}")
    print("Publication : aucune — validation humaine obligatoire.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
