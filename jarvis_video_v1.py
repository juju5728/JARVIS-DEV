"""JARVIS VIDEO V1 - noyau de préparation de montage.

Cette première version ne publie rien et ne télécharge aucun média.
Elle construit une timeline déterministe pour une vidéo verticale 9:16.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import json

WIDTH, HEIGHT = 1080, 1920

@dataclass(frozen=True)
class Scene:
    title: str
    duration_s: float
    narration: str
    media: str | None = None
    caption: str | None = None

    def __post_init__(self):
        if not self.title.strip():
            raise ValueError("Le titre de scène est obligatoire")
        if self.duration_s <= 0:
            raise ValueError("La durée doit être positive")
        if not self.narration.strip():
            raise ValueError("La narration est obligatoire")

@dataclass
class VideoProject:
    title: str
    scenes: list[Scene] = field(default_factory=list)
    width: int = WIDTH
    height: int = HEIGHT
    approval_required: bool = True

    def add_scene(self, scene: Scene) -> None:
        self.scenes.append(scene)

    @property
    def duration_s(self) -> float:
        return round(sum(scene.duration_s for scene in self.scenes), 3)

    def timeline(self) -> list[dict]:
        cursor = 0.0
        result = []
        for index, scene in enumerate(self.scenes, start=1):
            start = round(cursor, 3)
            cursor = round(cursor + scene.duration_s, 3)
            result.append({
                "index": index,
                "title": scene.title,
                "start_s": start,
                "end_s": cursor,
                "duration_s": scene.duration_s,
                "narration": scene.narration,
                "caption": scene.caption or scene.narration,
                "media": scene.media,
            })
        return result

    def manifest(self) -> dict:
        return {
            "version": 1,
            "title": self.title,
            "format": {"width": self.width, "height": self.height, "aspect_ratio": "9:16"},
            "approval_required": self.approval_required,
            "duration_s": self.duration_s,
            "timeline": self.timeline(),
            "status": "DRAFT",
            "publication": "MANUAL_APPROVAL_ONLY",
        }

    def save_manifest(self, path: str | Path) -> Path:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_text(json.dumps(self.manifest(), ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(destination)
        return destination
