#!/usr/bin/env python3
"""Audit the readiness of JARVIS Content video projects without rendering or publishing."""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path, PureWindowsPath
from typing import Any

TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})$")


def _srt_seconds(value: str) -> float:
    match = TIME_RE.fullmatch(value.strip())
    if not match:
        raise ValueError(f"horodatage invalide : {value!r}")
    h, m, s, ms = map(int, match.groups())
    return h * 3600 + m * 60 + s + ms / 1000


def validate_srt(path: Path, duration: float) -> list[str]:
    errors: list[str] = []
    if not path.is_file():
        return [f"Sous-titres absents : {path.name}"]
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as exc:
        return [f"Lecture SRT impossible : {exc}"]

    cues: list[tuple[float, float]] = []
    for number, line in enumerate(lines, 1):
        if "-->" not in line:
            continue
        parts = [part.strip() for part in line.split("-->")]
        if len(parts) != 2:
            errors.append(f"Ligne SRT {number} : séparateur temporel invalide.")
            continue
        try:
            start, end = map(_srt_seconds, parts)
        except ValueError as exc:
            errors.append(f"Ligne SRT {number} : {exc}")
            continue
        if end <= start:
            errors.append(f"Ligne SRT {number} : fin antérieure ou égale au début.")
        if start < 0 or end > duration + 0.05:
            errors.append(f"Ligne SRT {number} : sous-titre hors de la durée vidéo.")
        if cues and start < cues[-1][1] - 0.001:
            errors.append(f"Ligne SRT {number} : chevauchement avec le sous-titre précédent.")
        if cues and start < cues[-1][0]:
            errors.append(f"Ligne SRT {number} : ordre chronologique incorrect.")
        cues.append((start, end))
    if not cues:
        errors.append("Aucun sous-titre horodaté.")
    return errors


def audit_project(project: Path) -> dict[str, Any] | None:
    timeline_path = project / "timeline.json"
    if not timeline_path.is_file():
        if any((project / name).is_file() for name in ("script.txt", "narration.txt")):
            return {
                "project": project.name,
                "status": "PREPARATION",
                "duration_s": None,
                "scenes": 0,
                "images_present": 0,
                "missing": ["timeline.json"],
                "errors": [],
                "next_step": "Créer une timeline de six scènes avant le rendu.",
            }
        return None

    errors: list[str] = []
    missing: list[str] = []
    try:
        data = json.loads(timeline_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return {
            "project": project.name, "status": "BLOCKED", "duration_s": None,
            "scenes": 0, "images_present": 0, "missing": [],
            "errors": [f"timeline.json illisible : {exc}"],
            "next_step": "Corriger le JSON de la timeline.",
        }

    if not isinstance(data, dict):
        data = {}
        errors.append("La timeline doit être un objet JSON.")

    fmt = data.get("format")
    if not isinstance(fmt, dict) or fmt.get("width") != 1080 or fmt.get("height") != 1920:
        errors.append("Format attendu : 1080 × 1920 (9:16).")
    if isinstance(fmt, dict) and fmt.get("fps") != 30:
        errors.append("Cadence attendue : 30 images/s.")
    if data.get("approval_required") is not True:
        errors.append("La validation humaine doit rester obligatoire.")

    scenes = data.get("timeline")
    if not isinstance(scenes, list) or len(scenes) != 6:
        errors.append("La timeline doit contenir exactement six scènes.")
        scenes = scenes if isinstance(scenes, list) else []

    cursor = 0.0
    seen: set[str] = set()
    images_present = 0
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            errors.append(f"Scène {index} invalide.")
            continue
        start, end, scene_duration = scene.get("start_s"), scene.get("end_s"), scene.get("duration_s")
        numeric = (start, end, scene_duration)
        if any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v))
            for v in numeric
        ):
            errors.append(f"Scène {index} : horaires/durée invalides.")
        else:
            start, end, scene_duration = map(float, numeric)
            if abs(start - cursor) > 0.001:
                errors.append(f"Scène {index} : rupture ou chevauchement dans la timeline.")
            if end <= start or scene_duration <= 0 or abs((end - start) - scene_duration) > 0.001:
                errors.append(f"Scène {index} : durée incohérente.")
            cursor = end

        raw_media = scene.get("media")
        if not isinstance(raw_media, str) or not raw_media.strip():
            errors.append(f"Scène {index} : chemin média absent.")
            continue
        media = Path(raw_media)
        win_media = PureWindowsPath(raw_media)
        if media.is_absolute() or win_media.is_absolute() or win_media.drive or ".." in media.parts or ".." in win_media.parts:
            errors.append(f"Scène {index} : chemin média non sûr.")
            continue
        if win_media.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            errors.append(f"Scène {index} : extension d'image non prise en charge.")
            continue
        normalized = raw_media.replace("\\", "/").casefold()
        if normalized in seen:
            errors.append(f"Scène {index} : visuel dupliqué.")
        seen.add(normalized)
        media_path = project / media
        if media_path.is_file() and media_path.stat().st_size > 0:
            images_present += 1
        elif media_path.is_file():
            missing.append(f"{raw_media} (fichier vide)")
        else:
            missing.append(raw_media)

    declared_duration = data.get("duration_s")
    if (
        isinstance(declared_duration, bool)
        or not isinstance(declared_duration, (int, float))
        or not math.isfinite(float(declared_duration))
        or abs(float(declared_duration) - cursor) > 0.001
    ):
        errors.append("La durée totale ne correspond pas à la timeline.")
        duration = cursor
    else:
        duration = float(declared_duration)

    errors.extend(validate_srt(project / "subtitles.srt", duration))
    narration = project / "narration.txt"
    try:
        narration_ready = narration.is_file() and bool(narration.read_text(encoding="utf-8").strip())
    except (OSError, UnicodeError):
        narration_ready = False
    if not narration_ready:
        missing.append("narration.txt")
    audio = project / "assets" / "narration.mp3"
    if not audio.is_file():
        missing.append("assets/narration.mp3")
    elif audio.stat().st_size == 0:
        missing.append("assets/narration.mp3 (fichier vide)")
    renderer_candidates = (
        project / "render_video.py",
        project.parent / "pluie_poissons_yoro" / "render_video.py",
    )
    if not any(candidate.is_file() and candidate.stat().st_size > 0 for candidate in renderer_candidates):
        missing.append("render_video.py (moteur de rendu)")

    output = project / "exports" / f"{project.name}_final.mp4"
    if output.is_file() and output.stat().st_size > 0 and not errors and not missing:
        status = "EXPORTED"
        next_step = "Contrôler le MP4 sur mobile puis obtenir la validation humaine."
    elif output.is_file() and output.stat().st_size == 0:
        errors.append("Le MP4 exporté est vide.")
        status = "BLOCKED"
        next_step = "Relancer le rendu et vérifier le fichier MP4."
    elif errors or missing:
        status = "BLOCKED"
        next_step = "Corriger les erreurs et fournir les ressources manquantes avant le rendu."
    else:
        status = "READY_TO_RENDER"
        next_step = "Lancer le moteur FFmpeg puis vérifier le MP4 exporté."

    return {
        "project": project.name,
        "status": status,
        "duration_s": duration,
        "scenes": len(scenes),
        "images_present": images_present,
        "missing": missing,
        "errors": errors,
        "next_step": next_step,
    }


def audit_projects(projects_dir: Path) -> list[dict[str, Any]]:
    if not projects_dir.is_dir():
        raise FileNotFoundError(f"Dossier projets introuvable : {projects_dir}")
    reports = []
    for project in sorted(path for path in projects_dir.iterdir() if path.is_dir()):
        result = audit_project(project)
        if result is not None:
            reports.append(result)
    return reports


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--projects-dir", type=Path,
        default=Path(__file__).resolve().parent / "projects",
        help="Dossier contenant les projets vidéo.",
    )
    parser.add_argument("--json", action="store_true", help="Afficher le rapport en JSON.")
    parser.add_argument("--strict", action="store_true", help="Retourner un code non nul si un projet n'est pas prêt ou rendu.")
    args = parser.parse_args()
    try:
        reports = audit_projects(args.projects_dir.resolve())
    except (OSError, FileNotFoundError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        print("JARVIS CONTENT — AUDIT DE PRODUCTION")
        for item in reports:
            print(f"\n{item['project']} — {item['status']}")
            print(f"  Scènes : {item['scenes']} | Images présentes : {item['images_present']}/6")
            if item["missing"]:
                print("  Manquants : " + ", ".join(item["missing"]))
            for error in item["errors"]:
                print("  ERREUR : " + error)
            print("  Suite : " + item["next_step"])
        if not reports:
            print("Aucun projet vidéo détecté.")

    incomplete = not reports or any(item["status"] not in {"READY_TO_RENDER", "EXPORTED"} for item in reports)
    return 1 if args.strict and incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())
