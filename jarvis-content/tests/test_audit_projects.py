"""Offline regression tests for the JARVIS Content production audit."""
import json
import sys
from pathlib import Path

AUDIT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AUDIT_DIR))

from audit_projects import audit_project  # noqa: E402


def build_project(tmp_path: Path, name: str = "demo") -> Path:
    project = tmp_path / name
    image_dir = project / "assets" / "images"
    image_dir.mkdir(parents=True)
    (project / "assets" / "narration.mp3").write_bytes(b"fake-audio")
    (project / "narration.txt").write_text("Narration de test.", encoding="utf-8")
    (project / "render_video.py").write_text("# test renderer\n", encoding="utf-8")

    scenes = []
    subtitle_lines = []
    for index in range(1, 7):
        filename = f"scene_{index}.png"
        (image_dir / filename).write_bytes(b"fake-image")
        start = index - 1
        end = index
        scenes.append({
            "index": index,
            "start_s": start,
            "end_s": end,
            "duration_s": 1,
            "media": f"assets/images/{filename}",
        })
        subtitle_lines.extend([
            str(index),
            f"00:00:{start:02d},000 --> 00:00:{start:02d},900",
            f"Scène {index}",
            "",
        ])

    timeline = {
        "format": {"width": 1080, "height": 1920, "fps": 30},
        "approval_required": True,
        "duration_s": 6,
        "timeline": scenes,
    }
    (project / "timeline.json").write_text(
        json.dumps(timeline, ensure_ascii=False), encoding="utf-8"
    )
    (project / "subtitles.srt").write_text(
        "\n".join(subtitle_lines), encoding="utf-8"
    )
    return project


def read_timeline(project: Path) -> dict:
    return json.loads((project / "timeline.json").read_text(encoding="utf-8"))


def write_timeline(project: Path, data: dict) -> None:
    (project / "timeline.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )


def test_complete_project_is_ready_to_render(tmp_path: Path) -> None:
    report = audit_project(build_project(tmp_path))
    assert report is not None
    assert report["status"] == "READY_TO_RENDER"
    assert report["scenes"] == 6
    assert report["images_present"] == 6
    assert report["missing"] == []
    assert report["errors"] == []


def test_missing_image_blocks_project_and_reports_count(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    (project / "assets" / "images" / "scene_4.png").unlink()

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert report["images_present"] == 5
    assert "assets/images/scene_4.png" in report["missing"]


def test_duplicate_image_is_rejected(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    data = read_timeline(project)
    data["timeline"][5]["media"] = data["timeline"][0]["media"]
    write_timeline(project, data)

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert any("visuel dupliqué" in error for error in report["errors"])


def test_parent_traversal_path_is_rejected(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    data = read_timeline(project)
    data["timeline"][0]["media"] = "../outside.png"
    write_timeline(project, data)

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert any("chemin média non sûr" in error for error in report["errors"])


def test_windows_parent_traversal_path_is_rejected(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    data = read_timeline(project)
    data["timeline"][0]["media"] = r"..\\outside.png"
    write_timeline(project, data)

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert any("chemin média non sûr" in error for error in report["errors"])


def test_overlapping_subtitles_are_rejected(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    subtitles = project / "subtitles.srt"
    content = subtitles.read_text(encoding="utf-8")
    content = content.replace(
        "00:00:01,000 --> 00:00:02,900",
        "00:00:00,500 --> 00:00:02,900",
    )
    subtitles.write_text(content, encoding="utf-8")

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert any("chevauchement" in error for error in report["errors"])


def test_non_empty_mp4_is_marked_exported_but_not_approved(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    exports = project / "exports"
    exports.mkdir()
    (exports / "demo_final.mp4").write_bytes(b"fake-mp4")

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "EXPORTED"
    assert "validation humaine" in report["next_step"]


def test_empty_mp4_is_rejected(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    exports = project / "exports"
    exports.mkdir()
    (exports / "demo_final.mp4").write_bytes(b"")

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert any("MP4 exporté est vide" in error for error in report["errors"])


def test_project_without_timeline_stays_in_preparation(tmp_path: Path) -> None:
    project = tmp_path / "unfinished"
    project.mkdir()
    (project / "narration.txt").write_text("À écrire.", encoding="utf-8")

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "PREPARATION"
    assert report["missing"] == ["timeline.json"]

def test_zero_byte_image_is_not_counted_as_present(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    (project / "assets" / "images" / "scene_2.png").write_bytes(b"")

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert report["images_present"] == 5
    assert "assets/images/scene_2.png (fichier vide)" in report["missing"]


def test_zero_byte_audio_is_not_ready_to_render(tmp_path: Path) -> None:
    project = build_project(tmp_path)
    (project / "assets" / "narration.mp3").write_bytes(b"")

    report = audit_project(project)
    assert report is not None
    assert report["status"] == "BLOCKED"
    assert "assets/narration.mp3 (fichier vide)" in report["missing"]
